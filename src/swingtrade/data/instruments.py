"""Registry mestre de identidade de instrumentos (D-031).

SQLite é o registro canônico transacional de instrumentos, aliases, histórico de
símbolos e links entre entidades; Parquet guarda apenas séries volumosas.

Regras:

- `instrument_id` é um surrogate opaco, persistido e imutável, independente do
  ticker atual;
- apenas `SAME_ENTITY` com evidência unifica identidade;
- `SUCCESSOR_OF` liga dois instrumentos distintos e nunca funde IDs;
- coincidência de ticker entre fontes não é evidência de identidade.
"""

from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date, datetime
from uuid import uuid4

from swingtrade.data.pit import canonical_json, ensure_utc, iso_utc, sha256_text
from swingtrade.storage.sqlite import transaction

MAX_LINK_DEPTH = 8


class InstrumentError(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True, slots=True)
class Instrument:
    instrument_id: str
    created_at_utc: datetime
    created_by: str


def _record_hash(payload: Mapping[str, object]) -> str:
    return sha256_text(canonical_json(payload))


def _parse_session(value: str) -> date:
    return date.fromisoformat(value)


def register_instrument(
    conn: sqlite3.Connection,
    *,
    created_at: datetime,
    created_by: str,
) -> str:
    """Cria um novo instrumento com ID opaco e persistido."""
    instrument_id = f"ins_{uuid4().hex}"
    payload = {
        "instrument_id": instrument_id,
        "created_at_utc": iso_utc(created_at),
        "created_by": created_by,
    }
    with transaction(conn):
        conn.execute(
            "INSERT INTO instruments (instrument_id, created_at_utc, created_by, record_hash)"
            " VALUES (?, ?, ?, ?)",
            (instrument_id, iso_utc(created_at), created_by, _record_hash(payload)),
        )
    return instrument_id


def add_symbol_history(
    conn: sqlite3.Connection,
    *,
    instrument_id: str,
    symbol: str,
    effective_session: date,
    source: str,
    evidence_ref: str | None = None,
) -> None:
    payload = {
        "instrument_id": instrument_id,
        "symbol": symbol,
        "effective_session": effective_session.isoformat(),
        "source": source,
        "evidence_ref": evidence_ref or "",
    }
    try:
        with transaction(conn):
            conn.execute(
                "INSERT INTO symbol_history (instrument_id, symbol, effective_session, source,"
                " evidence_ref, record_hash) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    instrument_id,
                    symbol,
                    effective_session.isoformat(),
                    source,
                    evidence_ref,
                    _record_hash(payload),
                ),
            )
    except sqlite3.IntegrityError as exc:
        raise InstrumentError("SYMBOL_HISTORY_DUPLICATE", "fato de símbolo duplicado") from exc


def add_alias(
    conn: sqlite3.Connection,
    *,
    instrument_id: str,
    source: str,
    effective_session: date,
    alias_kind: str,
    symbol: str | None = None,
    source_instrument_key: str | None = None,
    evidence_ref: str | None = None,
) -> None:
    if alias_kind == "STRONG" and not source_instrument_key:
        raise InstrumentError("STRONG_ALIAS_WITHOUT_KEY", "alias STRONG exige chave da fonte")
    if alias_kind == "WEAK" and not symbol:
        raise InstrumentError("WEAK_ALIAS_WITHOUT_SYMBOL", "alias WEAK exige símbolo")
    if alias_kind not in {"STRONG", "WEAK"}:
        raise InstrumentError("ALIAS_KIND_INVALID", "alias_kind inválido")

    payload = {
        "instrument_id": instrument_id,
        "source": source,
        "alias_kind": alias_kind,
        "symbol": symbol or "",
        "source_instrument_key": source_instrument_key or "",
        "effective_session": effective_session.isoformat(),
        "evidence_ref": evidence_ref or "",
    }
    try:
        with transaction(conn):
            conn.execute(
                "INSERT INTO instrument_aliases (instrument_id, source, source_instrument_key,"
                " alias_kind, symbol, effective_session, evidence_ref, record_hash)"
                " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    instrument_id,
                    source,
                    source_instrument_key,
                    alias_kind,
                    symbol,
                    effective_session.isoformat(),
                    evidence_ref,
                    _record_hash(payload),
                ),
            )
    except sqlite3.IntegrityError:
        # Alias já registrado: reimportação idempotente.
        return


def add_link(
    conn: sqlite3.Connection,
    *,
    link_type: str,
    from_id: str,
    to_id: str,
    evidence_ref: str,
    created_at: datetime,
) -> None:
    if link_type not in {"SAME_ENTITY", "SUCCESSOR_OF"}:
        raise InstrumentError("LINK_TYPE_INVALID", "link_type inválido")
    if not evidence_ref or not evidence_ref.strip():
        raise InstrumentError("LINK_WITHOUT_EVIDENCE", "link exige evidence_ref")
    if from_id == to_id:
        raise InstrumentError("LINK_SELF_REFERENCE", "link não pode ligar um ID a si mesmo")
    payload = {
        "link_type": link_type,
        "from_id": from_id,
        "to_id": to_id,
        "evidence_ref": evidence_ref,
        "created_at_utc": iso_utc(created_at),
    }
    with transaction(conn):
        conn.execute(
            "INSERT INTO instrument_links (link_type, from_id, to_id, evidence_ref,"
            " created_at_utc, record_hash) VALUES (?, ?, ?, ?, ?, ?)",
            (link_type, from_id, to_id, evidence_ref, iso_utc(created_at), _record_hash(payload)),
        )


def _canonical(conn: sqlite3.Connection, instrument_id: str) -> str:
    """Segue apenas links `SAME_ENTITY` com evidência; `SUCCESSOR_OF` é ignorado."""
    current = instrument_id
    seen: set[str] = set()
    for _ in range(MAX_LINK_DEPTH):
        if current in seen:
            raise InstrumentError("AMBIGUOUS_ENTITY", "ciclo em links SAME_ENTITY")
        seen.add(current)
        row = conn.execute(
            "SELECT to_id FROM instrument_links"
            " WHERE link_type = 'SAME_ENTITY' AND from_id = ?"
            " ORDER BY link_id DESC LIMIT 1",
            (current,),
        ).fetchone()
        if row is None:
            return current
        current = str(row[0])
    raise InstrumentError("AMBIGUOUS_ENTITY", "cadeia SAME_ENTITY excede profundidade")


def resolve_strong_alias(
    conn: sqlite3.Connection,
    *,
    source: str,
    source_instrument_key: str,
) -> str | None:
    row = conn.execute(
        "SELECT instrument_id FROM instrument_aliases"
        " WHERE alias_kind = 'STRONG' AND source = ? AND source_instrument_key = ?",
        (source, source_instrument_key),
    ).fetchone()
    return None if row is None else _canonical(conn, str(row[0]))


def resolve_weak_alias(
    conn: sqlite3.Connection,
    *,
    source: str,
    symbol: str,
    session: date,
) -> str | None:
    row = conn.execute(
        "SELECT instrument_id FROM instrument_aliases"
        " WHERE alias_kind = 'WEAK' AND source = ? AND symbol = ? AND effective_session <= ?"
        " ORDER BY effective_session DESC, alias_id DESC LIMIT 1",
        (source, symbol, session.isoformat()),
    ).fetchone()
    return None if row is None else _canonical(conn, str(row[0]))


def resolve_symbol(
    conn: sqlite3.Connection,
    *,
    symbol: str,
    session: date,
    source: str | None = None,
) -> str:
    if source is not None:
        instrument_id = resolve_weak_alias(conn, source=source, symbol=symbol, session=session)
        if instrument_id is None:
            raise InstrumentError("SYMBOL_UNKNOWN", "símbolo desconhecido para a fonte e sessão")
        return instrument_id

    rows = conn.execute(
        "SELECT instrument_id FROM instrument_aliases"
        " WHERE alias_kind = 'WEAK' AND symbol = ? AND effective_session <= ?",
        (symbol, session.isoformat()),
    ).fetchall()
    candidates = {_canonical(conn, str(row[0])) for row in rows}
    if not candidates:
        raise InstrumentError("SYMBOL_UNKNOWN", "símbolo desconhecido na sessão")
    if len(candidates) > 1:
        raise InstrumentError(
            "SYMBOL_AMBIGUOUS",
            "símbolo presente em mais de um instrumento; exige fonte ou evidência de identidade",
        )
    return candidates.pop()


def register_observation(
    conn: sqlite3.Connection,
    *,
    source: str,
    symbol: str,
    session: date,
    created_at: datetime,
    created_by: str,
    source_instrument_key: str | None = None,
    evidence_ref: str | None = None,
) -> str:
    """Mapeia uma observação a um instrumento, criando-o apenas quando necessário.

    Continuidade dentro da mesma fonte é a hipótese nula; troca de identidade
    exige evento explícito (`split_identity`). Entre fontes não há merge sem
    `SAME_ENTITY` com evidência.
    """
    if source_instrument_key:
        existing = resolve_strong_alias(
            conn, source=source, source_instrument_key=source_instrument_key
        )
        if existing is not None:
            return existing

    existing_weak = resolve_weak_alias(conn, source=source, symbol=symbol, session=session)
    if existing_weak is not None:
        if source_instrument_key:
            add_alias(
                conn,
                instrument_id=existing_weak,
                source=source,
                effective_session=session,
                alias_kind="STRONG",
                source_instrument_key=source_instrument_key,
                evidence_ref=evidence_ref,
            )
        return existing_weak

    instrument_id = register_instrument(conn, created_at=created_at, created_by=created_by)
    add_symbol_history(
        conn,
        instrument_id=instrument_id,
        symbol=symbol,
        effective_session=session,
        source=source,
        evidence_ref=evidence_ref,
    )
    add_alias(
        conn,
        instrument_id=instrument_id,
        source=source,
        effective_session=session,
        alias_kind="WEAK",
        symbol=symbol,
        evidence_ref=evidence_ref,
    )
    if source_instrument_key:
        add_alias(
            conn,
            instrument_id=instrument_id,
            source=source,
            effective_session=session,
            alias_kind="STRONG",
            source_instrument_key=source_instrument_key,
            evidence_ref=evidence_ref,
        )
    return instrument_id


def record_symbol_change(
    conn: sqlite3.Connection,
    *,
    instrument_id: str,
    source: str,
    new_symbol: str,
    session: date,
    evidence_ref: str,
) -> None:
    """Troca de ticker: mesmo instrumento, novo intervalo de símbolo."""
    if not evidence_ref:
        raise InstrumentError("SYMBOL_CHANGE_WITHOUT_EVIDENCE", "troca de ticker exige evidência")
    add_symbol_history(
        conn,
        instrument_id=instrument_id,
        symbol=new_symbol,
        effective_session=session,
        source=source,
        evidence_ref=evidence_ref,
    )
    add_alias(
        conn,
        instrument_id=instrument_id,
        source=source,
        effective_session=session,
        alias_kind="WEAK",
        symbol=new_symbol,
        evidence_ref=evidence_ref,
    )


def split_identity(
    conn: sqlite3.Connection,
    *,
    source: str,
    symbol: str,
    session: date,
    evidence_ref: str,
    created_at: datetime,
    created_by: str,
) -> str:
    """Reuso de ticker com evidência: inicia um novo instrumento para o símbolo."""
    if not evidence_ref:
        raise InstrumentError("IDENTITY_SPLIT_WITHOUT_EVIDENCE", "reuso exige evidência")
    instrument_id = register_instrument(conn, created_at=created_at, created_by=created_by)
    add_symbol_history(
        conn,
        instrument_id=instrument_id,
        symbol=symbol,
        effective_session=session,
        source=source,
        evidence_ref=evidence_ref,
    )
    add_alias(
        conn,
        instrument_id=instrument_id,
        source=source,
        effective_session=session,
        alias_kind="WEAK",
        symbol=symbol,
        evidence_ref=evidence_ref,
    )
    return instrument_id


def symbol_for(
    conn: sqlite3.Connection,
    *,
    instrument_id: str,
    session: date,
    source: str,
) -> str:
    row = conn.execute(
        "SELECT symbol FROM symbol_history"
        " WHERE instrument_id = ? AND source = ? AND effective_session <= ?"
        " ORDER BY effective_session DESC LIMIT 1",
        (instrument_id, source, session.isoformat()),
    ).fetchone()
    if row is None:
        raise InstrumentError("SYMBOL_UNKNOWN", "sem símbolo registrado até a sessão")
    return str(row[0])


def list_instruments(conn: sqlite3.Connection) -> tuple[Instrument, ...]:
    rows = conn.execute(
        "SELECT instrument_id, created_at_utc, created_by FROM instruments ORDER BY instrument_id"
    ).fetchall()
    return tuple(
        Instrument(
            instrument_id=str(row[0]),
            created_at_utc=ensure_utc(
                datetime.fromisoformat(str(row[1]).replace("Z", "+00:00")), field="created_at_utc"
            ),
            created_by=str(row[2]),
        )
        for row in rows
    )
