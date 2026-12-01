"""Preflight de cota para consultas de dados; sem I/O nem rede."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from swingtrade.storage.quota_ledger import LIMIT_NOT_SPECIFIED


class ProviderQuotaBlock(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True, slots=True)
class ProviderDemand:
    provider_id: str
    endpoint: str
    calendar_month: str
    unique_symbols: int
    requests_hour: int
    requests_day: int
    bytes_estimated: int


def preflight_provider_usage(
    *,
    provider_id: str,
    endpoint: str,
    calendar_month: str,
    unique_symbols: int,
    requests_hour: int,
    requests_day: int,
    bytes_estimated: int,
    limits_verified: bool,
    monthly_symbol_limit: int | None,
    requests_hour_limit: int | None,
    requests_day_limit: int | None,
    bandwidth_bytes_per_month_limit: int | None,
) -> dict[str, Any]:
    if not limits_verified:
        raise ProviderQuotaBlock(
            "PROVIDER_LIMITS_UNVERIFIED",
            "limites do provedor não foram confirmados; backfill/campanha bloqueados",
        )
    if min(unique_symbols, requests_hour, requests_day, bytes_estimated) < 0:
        raise ProviderQuotaBlock(
            "PROVIDER_USAGE_INVALID",
            "demanda planejada não pode ser negativa",
        )

    limits: tuple[tuple[str, int | None], ...] = (
        ("monthly_symbols", monthly_symbol_limit),
        ("requests_hour", requests_hour_limit),
        ("requests_day", requests_day_limit),
        ("bandwidth_bytes_per_month", bandwidth_bytes_per_month_limit),
    )
    if any(limit is None or limit < 0 for _, limit in limits):
        raise ProviderQuotaBlock(
            "PROVIDER_LIMIT_UNKNOWN",
            "limite confirmado ausente no preflight",
        )

    demand: dict[str, int] = {
        "monthly_symbols": unique_symbols,
        "requests_hour": requests_hour,
        "requests_day": requests_day,
        "bandwidth_bytes_per_month": bytes_estimated,
    }
    fractions: dict[str, float] = {}
    not_specified: list[str] = []
    for name, limit in limits:
        if limit is None:
            continue
        if limit == LIMIT_NOT_SPECIFIED:
            not_specified.append(name)
            continue
        fractions[name] = demand[name] / limit
    if not fractions:
        raise ProviderQuotaBlock(
            "PROVIDER_LIMIT_UNKNOWN",
            "nenhuma dimensão de cota tem teto confirmado",
        )

    used_fraction = max(fractions.values())
    if used_fraction > 0.90:
        raise ProviderQuotaBlock(
            "PROVIDER_QUOTA_BLOCKED",
            "demanda excede 90% do limite confirmado",
        )

    return {
        "status": "OK",
        "allowed": True,
        "provider_id": provider_id,
        "endpoint": endpoint,
        "calendar_month": calendar_month,
        "unique_symbols": unique_symbols,
        "requests_hour": requests_hour,
        "requests_day": requests_day,
        "bytes_estimated": bytes_estimated,
        "used_fraction": round(used_fraction, 6),
        "margin_fraction": round(1.0 - used_fraction, 6),
        "constrained_dimensions": sorted(fractions),
        "limits_not_specified": sorted(not_specified),
    }
