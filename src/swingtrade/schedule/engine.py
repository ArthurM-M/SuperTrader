"""Execução única por etapa com tentativas limitadas (D-036).

O motor não cria timers nem loops de polling: recebe o relógio e o `sleeper`
injetados. Tentativas acontecem dentro de **uma** execução reivindicada; após
`CLAIMED` sem desfecho, um reinício produz `ABANDONED` e nunca reexecuta.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime

from swingtrade.schedule import ledger
from swingtrade.schedule.steps import ScheduledStep, StepDecision

Handler = Callable[[int], bool]
Sleeper = Callable[[float], None]
Clock = Callable[[], datetime]

# Três tentativas totais => dois intervalos sucessivos: t0, t0+60s, t0+360s.
BACKOFF_SECONDS: tuple[int, ...] = (60, 300)


@dataclass(frozen=True, slots=True)
class StepOutcome:
    session_date: str
    step: str
    decision: str
    executed: bool
    attempts: int
    terminal: str | None
    reason: str


def _outcome(
    entry: ScheduledStep,
    *,
    decision: StepDecision,
    executed: bool,
    attempts: int,
    terminal: str | None,
    reason: str,
) -> StepOutcome:
    return StepOutcome(
        session_date=entry.session_date.isoformat(),
        step=str(entry.step),
        decision=str(decision),
        executed=executed,
        attempts=attempts,
        terminal=terminal,
        reason=reason,
    )


def run_step(
    conn: sqlite3.Connection,
    entry: ScheduledStep,
    *,
    now: datetime,
    handler: Handler,
    sleeper: Sleeper | None = None,
    clock: Clock | None = None,
    max_attempts: int = 3,
    backoff_seconds: tuple[int, ...] = BACKOFF_SECONDS,
) -> StepOutcome:
    """Executa a etapa no máximo uma vez; fora da janela não executa nada."""
    if max_attempts < 1:
        raise ValueError("max_attempts deve ser >= 1")
    decision = entry.decide(now)
    session = entry.session_date
    step = str(entry.step)

    if decision is StepDecision.NOT_YET:
        return _outcome(
            entry, decision=decision, executed=False, attempts=0, terminal=None, reason="NOT_YET"
        )

    if decision is StepDecision.MISSED_WINDOW:
        ledger.mark_missed_window(conn, session_date=session, step=step, occurred_at=now)
        return _outcome(
            entry,
            decision=decision,
            executed=False,
            attempts=0,
            terminal=ledger.MISSED_WINDOW,
            reason="WINDOW_EXPIRED",
        )

    existing = ledger.terminal_kind(conn, session_date=session, step=step)
    if existing is not None:
        return _outcome(
            entry,
            decision=decision,
            executed=False,
            attempts=ledger.attempt_count(conn, session_date=session, step=step),
            terminal=existing,
            reason="ALREADY_DONE",
        )

    if not ledger.claim(conn, session_date=session, step=step, occurred_at=now):
        return _outcome(
            entry,
            decision=decision,
            executed=False,
            attempts=ledger.attempt_count(conn, session_date=session, step=step),
            terminal=ledger.terminal_kind(conn, session_date=session, step=step),
            reason="ALREADY_CLAIMED",
        )

    current = now
    attempts = 0
    for attempt_no in range(1, max_attempts + 1):
        if attempt_no == 1:
            delta = 0
        else:
            index = min(attempt_no - 2, len(backoff_seconds) - 1)
            delta = backoff_seconds[index]
        if delta:
            if sleeper is None or clock is None:
                raise ledger.ScheduleError(
                    "SCHEDULER_NO_SLEEPER", "tentativas futuras exigem relógio e sleeper injetados"
                )
            sleeper(float(delta))
            current = clock()

        if current >= entry.deadline_utc:
            ledger.finish(
                conn,
                session_date=session,
                step=step,
                kind=ledger.FAILED_FINAL,
                occurred_at=current,
                detail={"reason": "WINDOW_EXPIRED"},
            )
            return _outcome(
                entry,
                decision=decision,
                executed=True,
                attempts=attempts,
                terminal=ledger.FAILED_FINAL,
                reason="WINDOW_EXPIRED",
            )

        ledger.record_attempt_started(
            conn, session_date=session, step=step, attempt_no=attempt_no, occurred_at=current
        )
        attempts += 1
        detail: dict[str, object] = {}
        try:
            succeeded = bool(handler(attempt_no))
        except Exception as exc:  # handler não pode derrubar a etapa silenciosamente
            succeeded = False
            detail = {"error": type(exc).__name__}
        ledger.record_attempt_outcome(
            conn,
            session_date=session,
            step=step,
            attempt_no=attempt_no,
            succeeded=succeeded,
            occurred_at=current,
            detail=detail,
        )
        if succeeded:
            ledger.finish(
                conn,
                session_date=session,
                step=step,
                kind=ledger.COMPLETED,
                occurred_at=current,
                detail={"attempt_no": attempt_no},
            )
            return _outcome(
                entry,
                decision=decision,
                executed=True,
                attempts=attempts,
                terminal=ledger.COMPLETED,
                reason="COMPLETED",
            )

    terminal_now = clock() if clock is not None else current
    ledger.finish(
        conn,
        session_date=session,
        step=step,
        kind=ledger.FAILED_FINAL,
        occurred_at=terminal_now,
        detail={"reason": "ATTEMPTS_EXHAUSTED"},
    )
    return _outcome(
        entry,
        decision=decision,
        executed=True,
        attempts=attempts,
        terminal=ledger.FAILED_FINAL,
        reason="ATTEMPTS_EXHAUSTED",
    )
