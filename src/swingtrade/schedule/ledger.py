"""Ledger append-only do scheduler (D-036).

Garantias no banco, não apenas no código:

- uma única reivindicação (`CLAIMED`) por sessão/etapa;
- um único estado terminal por sessão/etapa;
- várias tentativas com `attempt_no`, mas no máximo um desfecho
  (`ATTEMPT_SUCCEEDED` ou `ATTEMPT_FAILED`) por número de tentativa.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Mapping
from datetime import date, datetime
from typing import Any

from swingtrade.core.time import to_iso_utc, utc_now
from swingtrade.storage.sqlite import transaction

CLAIMED = "CLAIMED"
ATTEMPT_STARTED = "ATTEMPT_STARTED"
ATTEMPT_SUCCEEDED = "ATTEMPT_SUCCEEDED"
ATTEMPT_FAILED = "ATTEMPT_FAILED"
COMPLETED = "COMPLETED"
FAILED_FINAL = "FAILED_FINAL"
ABANDONED = "ABANDONED"
MISSED_WINDOW = "MISSED_WINDOW"
SKIPPED = "SKIPPED"

TERMINAL_KINDS = frozenset({COMPLETED, FAILED_FINAL, ABANDONED, MISSED_WINDOW, SKIPPED})


class ScheduleError(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


def _record_hash(payload: Mapping[str, Any]) -> str:
    canonical = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def record_transition(
    conn: sqlite3.Connection,
    *,
    session_date: date,
    step: str,
    kind: str,
    occurred_at: datetime | None = None,
    attempt_no: int | None = None,
    detail: Mapping[str, Any] | None = None,
    duplicate_as: str | None = None,
) -> int | None:
    """Insere uma transição; retorna `None` quando `duplicate_as` absorve a duplicata."""
    moment = occurred_at or utc_now()
    payload = {
        "session_date": session_date.isoformat(),
        "step": step,
        "kind": kind,
        "attempt_no": attempt_no,
        "occurred_at_utc": to_iso_utc(moment),
        "detail": dict(detail or {}),
    }
    try:
        with transaction(conn):
            cursor = conn.execute(
                """
                INSERT INTO schedule_transitions (
                    session_date, step, kind, attempt_no, occurred_at_utc,
                    detail_json, record_hash
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    session_date.isoformat(),
                    step,
                    kind,
                    attempt_no,
                    to_iso_utc(moment),
                    json.dumps(dict(detail or {}), sort_keys=True, ensure_ascii=False),
                    _record_hash(payload),
                ),
            )
            inserted = cursor.lastrowid
    except sqlite3.IntegrityError as exc:
        if duplicate_as is not None:
            return None
        message = str(exc)
        if kind == CLAIMED or "ux_schedule_claim" in message:
            raise ScheduleError("ALREADY_CLAIMED", "etapa já reivindicada") from exc
        if kind == ATTEMPT_STARTED or "ux_schedule_attempt_start" in message:
            raise ScheduleError("ATTEMPT_ALREADY_STARTED", "tentativa já iniciada") from exc
        if kind in {ATTEMPT_SUCCEEDED, ATTEMPT_FAILED} or "ux_schedule_attempt_outcome" in message:
            raise ScheduleError(
                "ATTEMPT_OUTCOME_CONFLICT",
                "tentativa já possui desfecho; sucesso e falha são mutuamente exclusivos",
            ) from exc
        if kind in TERMINAL_KINDS or "ux_schedule_terminal" in message:
            raise ScheduleError("ALREADY_TERMINAL", "etapa já possui estado terminal") from exc
        raise ScheduleError("SCHEDULE_INTEGRITY_ERROR", "violação de integridade") from exc
    return None if inserted is None else int(inserted)


def claim(
    conn: sqlite3.Connection,
    *,
    session_date: date,
    step: str,
    occurred_at: datetime | None = None,
) -> bool:
    """Reivindica a etapa; `False` significa que outra execução já a possui."""
    inserted = record_transition(
        conn,
        session_date=session_date,
        step=step,
        kind=CLAIMED,
        occurred_at=occurred_at,
        duplicate_as="CLAIMED",
    )
    return inserted is not None


def record_attempt_started(
    conn: sqlite3.Connection,
    *,
    session_date: date,
    step: str,
    attempt_no: int,
    occurred_at: datetime | None = None,
) -> None:
    record_transition(
        conn,
        session_date=session_date,
        step=step,
        kind=ATTEMPT_STARTED,
        attempt_no=attempt_no,
        occurred_at=occurred_at,
    )


def record_attempt_outcome(
    conn: sqlite3.Connection,
    *,
    session_date: date,
    step: str,
    attempt_no: int,
    succeeded: bool,
    occurred_at: datetime | None = None,
    detail: Mapping[str, Any] | None = None,
) -> None:
    record_transition(
        conn,
        session_date=session_date,
        step=step,
        kind=ATTEMPT_SUCCEEDED if succeeded else ATTEMPT_FAILED,
        attempt_no=attempt_no,
        occurred_at=occurred_at,
        detail=detail,
    )


def finish(
    conn: sqlite3.Connection,
    *,
    session_date: date,
    step: str,
    kind: str,
    occurred_at: datetime | None = None,
    detail: Mapping[str, Any] | None = None,
) -> None:
    if kind not in TERMINAL_KINDS:
        raise ScheduleError("INVALID_TERMINAL", "kind não é terminal")
    record_transition(
        conn,
        session_date=session_date,
        step=step,
        kind=kind,
        occurred_at=occurred_at,
        detail=detail,
    )


def mark_missed_window(
    conn: sqlite3.Connection,
    *,
    session_date: date,
    step: str,
    occurred_at: datetime | None = None,
) -> bool:
    """Registra a janela perdida uma única vez, sem catch-up."""
    inserted = record_transition(
        conn,
        session_date=session_date,
        step=step,
        kind=MISSED_WINDOW,
        occurred_at=occurred_at,
        duplicate_as="MISSED_WINDOW",
    )
    return inserted is not None


def terminal_kind(conn: sqlite3.Connection, *, session_date: date, step: str) -> str | None:
    row = conn.execute(
        "SELECT kind FROM schedule_transitions"
        " WHERE session_date = ? AND step = ? AND kind IN"
        " ('COMPLETED', 'FAILED_FINAL', 'ABANDONED', 'MISSED_WINDOW', 'SKIPPED')"
        " ORDER BY transition_id LIMIT 1",
        (session_date.isoformat(), step),
    ).fetchone()
    return None if row is None else str(row[0])


def is_claimed(conn: sqlite3.Connection, *, session_date: date, step: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM schedule_transitions"
        " WHERE session_date = ? AND step = ? AND kind = 'CLAIMED' LIMIT 1",
        (session_date.isoformat(), step),
    ).fetchone()
    return row is not None


def attempt_count(conn: sqlite3.Connection, *, session_date: date, step: str) -> int:
    row = conn.execute(
        "SELECT COUNT(*) FROM schedule_transitions"
        " WHERE session_date = ? AND step = ? AND kind = 'ATTEMPT_STARTED'",
        (session_date.isoformat(), step),
    ).fetchone()
    assert row is not None
    return int(row[0])


def recover_abandoned(
    conn: sqlite3.Connection,
    *,
    session_date: date,
    occurred_at: datetime | None = None,
) -> tuple[str, ...]:
    """Marca como `ABANDONED` etapas reivindicadas sem desfecho; nunca reexecuta."""
    rows = conn.execute(
        """
        SELECT t.step FROM schedule_transitions AS t
        WHERE t.session_date = ? AND t.kind = 'CLAIMED'
          AND NOT EXISTS (
              SELECT 1 FROM schedule_transitions AS d
              WHERE d.session_date = t.session_date AND d.step = t.step
                AND d.kind IN ('COMPLETED', 'FAILED_FINAL', 'ABANDONED', 'MISSED_WINDOW', 'SKIPPED')
          )
        ORDER BY t.step
        """,
        (session_date.isoformat(),),
    ).fetchall()
    abandoned: list[str] = []
    for row in rows:
        step = str(row[0])
        record_transition(
            conn,
            session_date=session_date,
            step=step,
            kind=ABANDONED,
            occurred_at=occurred_at,
            detail={"reason": "claim sem desfecho após reinício"},
            duplicate_as="ABANDONED",
        )
        abandoned.append(step)
    return tuple(abandoned)


def transitions(
    conn: sqlite3.Connection, *, session_date: date, step: str | None = None
) -> tuple[dict[str, Any], ...]:
    if step is None:
        rows = conn.execute(
            "SELECT * FROM schedule_transitions WHERE session_date = ? ORDER BY transition_id",
            (session_date.isoformat(),),
        ).fetchall()
    else:
        rows = conn.execute(
            "SELECT * FROM schedule_transitions"
            " WHERE session_date = ? AND step = ? ORDER BY transition_id",
            (session_date.isoformat(), step),
        ).fetchall()
    return tuple(dict(row) for row in rows)
