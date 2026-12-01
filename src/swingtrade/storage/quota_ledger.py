"""Ledger append-only de uso observado de provedores de dados."""

from __future__ import annotations

import hashlib
import json
import re
import sqlite3
from collections.abc import Iterable
from dataclasses import dataclass

from swingtrade.storage.sqlite import transaction

# Sentinela de limite "não especificado": o provedor não documenta teto para a
# dimensão (não significa teto zero). Toda linha que a use precisa de `note`.
LIMIT_NOT_SPECIFIED = 0


class QuotaLedgerError(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True, slots=True)
class ProviderUsageRecord:
    usage_seq: int
    provider_id: str
    endpoint: str
    calendar_month: str
    unique_symbols: int
    requests_hour: int
    requests_day: int
    bytes_observed: int
    limit_errors: int
    limits_verified_at: str | None
    limits_verified_url: str | None
    plan: str
    record_hash: str


@dataclass(frozen=True, slots=True)
class ProviderLimitsRecord:
    limits_seq: int
    provider_id: str
    endpoint: str
    plan: str
    monthly_symbol_limit: int
    requests_hour_limit: int
    requests_day_limit: int
    bandwidth_bytes_per_month_limit: int
    verified_at: str
    verified_url: str
    note: str | None
    record_hash: str


@dataclass(frozen=True, slots=True)
class VerifiedLimits:
    provider_id: str
    endpoint: str
    plan: str
    monthly_symbol_limit: int
    requests_hour_limit: int
    requests_day_limit: int
    bandwidth_bytes_per_month_limit: int
    verified_at: str
    verified_url: str


def _payload_hash(payload: dict[str, object]) -> str:
    payload_json = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(payload_json.encode("utf-8")).hexdigest()


def _normalize_symbols(symbols: Iterable[str]) -> set[str]:
    normalized: set[str] = set()
    for symbol in symbols:
        clean = symbol.strip().upper()
        if clean:
            normalized.add(clean)
    return normalized


def append_usage(
    conn: sqlite3.Connection,
    *,
    provider_id: str,
    endpoint: str,
    calendar_month: str,
    symbols: Iterable[str],
    requests_hour: int,
    requests_day: int,
    bytes_observed: int,
    limit_errors: int,
    limits_verified_at: str | None,
    limits_verified_url: str | None,
    plan: str,
) -> ProviderUsageRecord:
    if not provider_id.strip() or not endpoint.strip() or not plan.strip():
        raise QuotaLedgerError("PROVIDER_USAGE_INVALID", "provedor, endpoint ou plano vazio")
    if not re.fullmatch(r"\d{4}-\d{2}", calendar_month):
        raise QuotaLedgerError("PROVIDER_USAGE_INVALID", "mês de calendário inválido")
    if min(requests_hour, requests_day, bytes_observed, limit_errors) < 0:
        raise QuotaLedgerError("PROVIDER_USAGE_INVALID", "contadores não podem ser negativos")

    unique_symbols = len(_normalize_symbols(symbols))
    payload = {
        "provider_id": provider_id,
        "endpoint": endpoint,
        "calendar_month": calendar_month,
        "unique_symbols": unique_symbols,
        "requests_hour": requests_hour,
        "requests_day": requests_day,
        "bytes_observed": bytes_observed,
        "limit_errors": limit_errors,
        "limits_verified_at": limits_verified_at,
        "limits_verified_url": limits_verified_url,
        "plan": plan,
    }
    record_hash = _payload_hash(payload)

    try:
        with transaction(conn):
            row = conn.execute(
                "SELECT next_value FROM sequences WHERE name = 'provider_usage_seq'"
            ).fetchone()
            if row is None:
                raise QuotaLedgerError("PROVIDER_USAGE_INVALID", "sequência de uso ausente")
            usage_seq = int(row["next_value"])
            conn.execute(
                "UPDATE sequences SET next_value = next_value + 1 WHERE name = 'provider_usage_seq'"
            )
            conn.execute(
                """
                INSERT INTO provider_usage (
                    usage_seq, provider_id, endpoint, calendar_month, unique_symbols,
                    requests_hour, requests_day, bytes_observed, limit_errors,
                    limits_verified_at, limits_verified_url, plan, record_hash
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    usage_seq,
                    provider_id,
                    endpoint,
                    calendar_month,
                    unique_symbols,
                    requests_hour,
                    requests_day,
                    bytes_observed,
                    limit_errors,
                    limits_verified_at,
                    limits_verified_url,
                    plan,
                    record_hash,
                ),
            )
    except sqlite3.IntegrityError as exc:
        raise QuotaLedgerError("PROVIDER_USAGE_INVALID", "uso de provedor inválido") from exc

    return ProviderUsageRecord(
        usage_seq=usage_seq,
        provider_id=provider_id,
        endpoint=endpoint,
        calendar_month=calendar_month,
        unique_symbols=unique_symbols,
        requests_hour=requests_hour,
        requests_day=requests_day,
        bytes_observed=bytes_observed,
        limit_errors=limit_errors,
        limits_verified_at=limits_verified_at,
        limits_verified_url=limits_verified_url,
        plan=plan,
        record_hash=record_hash,
    )


def record_limits(
    conn: sqlite3.Connection,
    *,
    provider_id: str,
    endpoint: str,
    plan: str,
    monthly_symbol_limit: int,
    requests_hour_limit: int,
    requests_day_limit: int,
    bandwidth_bytes_per_month_limit: int,
    verified_at: str,
    verified_url: str,
    note: str | None = None,
) -> ProviderLimitsRecord:
    """Registra limites confirmados de um provedor (append-only, com hash).

    `LIMIT_NOT_SPECIFIED` (0) marca dimensão sem teto documentado e exige `note`;
    ao menos uma dimensão deve ter teto positivo. Nunca edita/deleta linhas.
    """
    if not provider_id.strip() or not endpoint.strip() or not plan.strip():
        raise QuotaLedgerError("PROVIDER_LIMITS_INVALID", "provedor, endpoint ou plano vazio")
    if not verified_at.strip() or not verified_url.strip():
        raise QuotaLedgerError(
            "PROVIDER_LIMITS_INVALID", "limite confirmado exige data e URL de evidência"
        )
    limits = (
        monthly_symbol_limit,
        requests_hour_limit,
        requests_day_limit,
        bandwidth_bytes_per_month_limit,
    )
    if min(limits) < 0:
        raise QuotaLedgerError(
            "PROVIDER_LIMITS_INVALID", "limites confirmados não podem ser negativos"
        )
    if LIMIT_NOT_SPECIFIED in limits and not (note and note.strip()):
        raise QuotaLedgerError(
            "PROVIDER_LIMITS_INVALID",
            "dimensão sem teto documentado exige nota explicativa",
        )
    if not any(limit > 0 for limit in limits):
        raise QuotaLedgerError(
            "PROVIDER_LIMITS_INVALID", "ao menos um limite confirmado deve ser positivo"
        )

    payload = {
        "provider_id": provider_id,
        "endpoint": endpoint,
        "plan": plan,
        "monthly_symbol_limit": monthly_symbol_limit,
        "requests_hour_limit": requests_hour_limit,
        "requests_day_limit": requests_day_limit,
        "bandwidth_bytes_per_month_limit": bandwidth_bytes_per_month_limit,
        "verified_at": verified_at,
        "verified_url": verified_url,
        "note": note,
    }
    record_hash = _payload_hash(payload)

    try:
        with transaction(conn):
            row = conn.execute(
                "SELECT next_value FROM sequences WHERE name = 'provider_limits_seq'"
            ).fetchone()
            if row is None:
                raise QuotaLedgerError("PROVIDER_LIMITS_INVALID", "sequência de limites ausente")
            limits_seq = int(row["next_value"])
            conn.execute(
                "UPDATE sequences SET next_value=next_value+1 WHERE name='provider_limits_seq'"
            )
            conn.execute(
                """
                INSERT INTO provider_limits (
                    limits_seq, provider_id, endpoint, plan, monthly_symbol_limit,
                    requests_hour_limit, requests_day_limit, bandwidth_bytes_per_month_limit,
                    verified_at, verified_url, note, record_hash
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    limits_seq,
                    provider_id,
                    endpoint,
                    plan,
                    monthly_symbol_limit,
                    requests_hour_limit,
                    requests_day_limit,
                    bandwidth_bytes_per_month_limit,
                    verified_at,
                    verified_url,
                    note,
                    record_hash,
                ),
            )
    except sqlite3.IntegrityError as exc:
        raise QuotaLedgerError("PROVIDER_LIMITS_INVALID", "limite de provedor inválido") from exc

    return ProviderLimitsRecord(
        limits_seq=limits_seq,
        provider_id=provider_id,
        endpoint=endpoint,
        plan=plan,
        monthly_symbol_limit=monthly_symbol_limit,
        requests_hour_limit=requests_hour_limit,
        requests_day_limit=requests_day_limit,
        bandwidth_bytes_per_month_limit=bandwidth_bytes_per_month_limit,
        verified_at=verified_at,
        verified_url=verified_url,
        note=note,
        record_hash=record_hash,
    )


def latest_verified_limits(
    conn: sqlite3.Connection, *, provider_id: str, endpoint: str
) -> VerifiedLimits | None:
    """Última linha de limite confirmado para provedor/endpoint, ou None se ausente."""
    row = conn.execute(
        """
        SELECT provider_id, endpoint, plan, monthly_symbol_limit, requests_hour_limit,
               requests_day_limit, bandwidth_bytes_per_month_limit, verified_at, verified_url
        FROM provider_limits
        WHERE provider_id = ? AND endpoint = ?
        ORDER BY limits_seq DESC
        LIMIT 1
        """,
        (provider_id, endpoint),
    ).fetchone()
    if row is None:
        return None
    return VerifiedLimits(
        provider_id=str(row["provider_id"]),
        endpoint=str(row["endpoint"]),
        plan=str(row["plan"]),
        monthly_symbol_limit=int(row["monthly_symbol_limit"]),
        requests_hour_limit=int(row["requests_hour_limit"]),
        requests_day_limit=int(row["requests_day_limit"]),
        bandwidth_bytes_per_month_limit=int(row["bandwidth_bytes_per_month_limit"]),
        verified_at=str(row["verified_at"]),
        verified_url=str(row["verified_url"]),
    )
