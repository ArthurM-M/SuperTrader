"""Tempo em UTC, com formato ISO-8601 estável para persistência."""

from __future__ import annotations

from datetime import UTC, datetime


def utc_now() -> datetime:
    """Instante atual com timezone UTC explícito."""
    return datetime.now(UTC)


def to_iso_utc(moment: datetime) -> str:
    """Serializa um datetime aware como UTC com sufixo Z e microssegundos."""
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("datetime deve ser timezone-aware")
    return moment.astimezone(UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")


def parse_iso_utc(value: str) -> datetime:
    """Lê um ISO-8601 com timezone e devolve em UTC."""
    normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
    moment = datetime.fromisoformat(normalized)
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("timestamp sem timezone")
    return moment.astimezone(UTC)
