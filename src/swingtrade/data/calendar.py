"""Calendário NYSE: visão operacional e histórico de conhecimento (D-028).

Duas visões deliberadamente separadas:

- `TradingCalendar` (operacional): sessões, abertura/fechamento oficiais em ET,
  early close e horizonte fechado. É usada pelo scheduler e por qualquer offset
  relativo ao fechamento oficial.
- `CalendarKnowledge` (conhecimento): o que o sistema podia saber e quando.
  Não inventa `announced_at`: fechamentos extraordinários sem URL primária
  ficam com evidência `LIBRARY_DATA` e disponibilidade igual ao instante do
  snapshot observado.

O runtime nunca importa `pandas_market_calendars`; o artefato CSV é congelado,
hasheado em `CALENDAR_META.json` e regenerado apenas por `scripts/`.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from functools import lru_cache
from importlib import resources
from typing import Any
from zoneinfo import ZoneInfo

EXCHANGE_TZ = ZoneInfo("America/New_York")
CALENDAR_START = date(2015, 1, 1)
CALENDAR_END = date(2030, 12, 31)
REFERENCE_PACKAGE = "swingtrade.data.reference"


class CalendarError(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True, slots=True)
class Session:
    session_date: date
    open_at: datetime
    close_at: datetime
    early_close: bool

    def offset_from_close(self, minutes: int) -> datetime:
        return self.close_at + timedelta(minutes=minutes)

    def offset_from_open(self, minutes: int) -> datetime:
        return self.open_at + timedelta(minutes=minutes)


@dataclass(frozen=True, slots=True)
class KnowledgeFact:
    fact_id: str
    session_date: date
    fact_type: str
    announced_at: datetime | None
    availability_evidence: str
    snapshot_observed_at: datetime
    source_ref: str
    notes: str = ""

    @property
    def available_at(self) -> datetime:
        return self.announced_at if self.announced_at is not None else self.snapshot_observed_at


def _parse_et(session_date: date, value: str) -> datetime:
    hour, minute = (int(part) for part in value.split(":"))
    local = datetime.combine(session_date, time(hour=hour, minute=minute), tzinfo=EXCHANGE_TZ)
    return local.astimezone(UTC)


def _parse_optional_utc(value: str) -> datetime | None:
    if not value.strip():
        return None
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(UTC)


def _sha256(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _reference_bytes(name: str) -> bytes:
    return resources.files(REFERENCE_PACKAGE).joinpath(name).read_bytes()


@lru_cache(maxsize=1)
def calendar_metadata() -> dict[str, Any]:
    raw = _reference_bytes("CALENDAR_META.json")
    meta = json.loads(raw.decode("utf-8"))
    if not isinstance(meta, dict):
        raise CalendarError("CALENDAR_META_INVALID", "metadados do calendário inválidos")
    return meta


def verify_calendar_artifact() -> dict[str, Any]:
    """Confere os hashes do CSV contra o manifesto do artefato."""
    meta = calendar_metadata()
    files = meta.get("files")
    if not isinstance(files, dict):
        raise CalendarError("CALENDAR_META_INVALID", "seção files ausente")
    for name, expected in files.items():
        recorded = _sha256(_reference_bytes(str(name)))
        if recorded != expected.get("sha256"):
            raise CalendarError("CALENDAR_ARTIFACT_HASH_MISMATCH", f"hash divergente em {name}")
    return meta


def _parse_schema_rows(text: str) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(text)))


class TradingCalendar:
    def __init__(self, sessions: dict[date, Session]) -> None:
        if not sessions:
            raise CalendarError("CALENDAR_EMPTY", "calendário sem sessões")
        self._sessions = sessions
        self._ordered = tuple(sorted(sessions))

    @classmethod
    def from_rows(cls, rows: list[dict[str, str]]) -> TradingCalendar:
        sessions: dict[date, Session] = {}
        for row in rows:
            session_date = date.fromisoformat(row["session_date"])
            sessions[session_date] = Session(
                session_date=session_date,
                open_at=_parse_et(session_date, row["open_et"]),
                close_at=_parse_et(session_date, row["close_et"]),
                early_close=row["early_close"].strip().lower() == "true",
            )
        return cls(sessions)

    @classmethod
    def load(cls) -> TradingCalendar:
        verify_calendar_artifact()
        text = _reference_bytes("nyse_schedule.csv").decode("utf-8")
        return cls.from_rows(_parse_schema_rows(text))

    def _check_horizon(self, session_date: date) -> None:
        if not (CALENDAR_START <= session_date <= CALENDAR_END):
            raise CalendarError(
                "CALENDAR_HORIZON_EXCEEDED",
                f"{session_date.isoformat()} fora do horizonte verificado",
            )

    def is_session(self, session_date: date) -> bool:
        self._check_horizon(session_date)
        return session_date in self._sessions

    def session(self, session_date: date) -> Session:
        self._check_horizon(session_date)
        found = self._sessions.get(session_date)
        if found is None:
            raise CalendarError("NOT_A_SESSION", f"{session_date.isoformat()} não é sessão NYSE")
        return found

    def sessions_between(self, start: date, end: date) -> tuple[Session, ...]:
        if end < start:
            raise CalendarError("INVALID_RANGE", "intervalo invertido")
        self._check_horizon(start)
        self._check_horizon(end)
        return tuple(self._sessions[d] for d in self._ordered if start <= d <= end)

    def official_close(self, session_date: date) -> datetime:
        return self.session(session_date).close_at

    def offset_from_close(self, session_date: date, minutes: int) -> datetime:
        return self.session(session_date).offset_from_close(minutes)

    def next_session(self, session_date: date) -> Session:
        self._check_horizon(session_date)
        for candidate in self._ordered:
            if candidate > session_date:
                return self._sessions[candidate]
        raise CalendarError("CALENDAR_HORIZON_EXCEEDED", "sem sessão posterior no horizonte")


class CalendarKnowledge:
    """Histórico de conhecimento do calendário (nunca inventa vintage)."""

    def __init__(self, facts: tuple[KnowledgeFact, ...]) -> None:
        self._facts = facts
        self._by_id = {fact.fact_id: fact for fact in facts}

    @classmethod
    def from_rows(cls, rows: list[dict[str, str]]) -> CalendarKnowledge:
        facts: list[KnowledgeFact] = []
        for row in rows:
            facts.append(
                KnowledgeFact(
                    fact_id=row["fact_id"],
                    session_date=date.fromisoformat(row["session_date"]),
                    fact_type=row["fact_type"],
                    announced_at=_parse_optional_utc(row["announced_at"]),
                    availability_evidence=row["availability_evidence"],
                    snapshot_observed_at=datetime.fromisoformat(
                        row["snapshot_observed_at"].replace("Z", "+00:00")
                    ).astimezone(UTC),
                    source_ref=row["source_ref"],
                    notes=row.get("notes", ""),
                )
            )
        return cls(tuple(facts))

    @classmethod
    def load(cls) -> CalendarKnowledge:
        verify_calendar_artifact()
        text = _reference_bytes("nyse_calendar_knowledge.csv").decode("utf-8")
        return cls.from_rows(_parse_schema_rows(text))

    def facts(self) -> tuple[KnowledgeFact, ...]:
        return self._facts

    def as_of(self, moment: datetime) -> tuple[KnowledgeFact, ...]:
        if moment.tzinfo is None or moment.utcoffset() is None:
            raise CalendarError("NAIVE_TIMESTAMP", "consulta de conhecimento exige timezone")
        reference = moment.astimezone(UTC)
        return tuple(
            sorted(
                (fact for fact in self._facts if fact.available_at <= reference),
                key=lambda fact: (fact.available_at, fact.fact_id),
            )
        )

    def require_pit(self, fact_id: str, moment: datetime) -> KnowledgeFact:
        """Falha fechado quando a evidência não sustenta uso point-in-time."""
        fact = self._by_id.get(fact_id)
        if fact is None:
            raise CalendarError("CALENDAR_FACT_UNKNOWN", "fato de calendário desconhecido")
        if moment.tzinfo is None or moment.utcoffset() is None:
            raise CalendarError("NAIVE_TIMESTAMP", "consulta de conhecimento exige timezone")
        if fact.availability_evidence == "NONE":
            raise CalendarError(
                "CALENDAR_VINTAGE_UNAVAILABLE", "fato sem evidência de disponibilidade histórica"
            )
        if fact.available_at > moment.astimezone(UTC):
            raise CalendarError(
                "CALENDAR_VINTAGE_UNAVAILABLE", "fato não disponível no instante consultado"
            )
        return fact
