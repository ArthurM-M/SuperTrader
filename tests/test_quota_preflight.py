from __future__ import annotations

import pytest

from swingtrade.data.quota import (
    ProviderQuotaBlock,
    preflight_provider_usage,
)


def test_unverified_limits_block_bulk_job() -> None:
    with pytest.raises(ProviderQuotaBlock) as exc_info:
        preflight_provider_usage(
            provider_id="tiingo",
            endpoint="eod",
            calendar_month="2026-11",
            unique_symbols=100,
            requests_hour=10,
            requests_day=100,
            bytes_estimated=1_000_000,
            limits_verified=False,
            monthly_symbol_limit=None,
            requests_hour_limit=None,
            requests_day_limit=None,
            bandwidth_bytes_per_month_limit=None,
        )
    assert exc_info.value.code == "PROVIDER_LIMITS_UNVERIFIED"


def test_preflight_blocks_at_more_than_90_percent() -> None:
    with pytest.raises(ProviderQuotaBlock) as exc_info:
        preflight_provider_usage(
            provider_id="tiingo",
            endpoint="eod",
            calendar_month="2026-11",
            unique_symbols=451,
            requests_hour=46,
            requests_day=901,
            bytes_estimated=901 * 1024 * 1024,
            limits_verified=True,
            monthly_symbol_limit=500,
            requests_hour_limit=50,
            requests_day_limit=1000,
            bandwidth_bytes_per_month_limit=1024 * 1024 * 1024,
        )
    assert exc_info.value.code == "PROVIDER_QUOTA_BLOCKED"


def test_preflight_accepts_90_percent_or_less() -> None:
    payload = preflight_provider_usage(
        provider_id="tiingo",
        endpoint="eod",
        calendar_month="2026-11",
        unique_symbols=450,
        requests_hour=45,
        requests_day=900,
        bytes_estimated=900 * 1024 * 1024,
        limits_verified=True,
        monthly_symbol_limit=500,
        requests_hour_limit=50,
        requests_day_limit=1000,
        bandwidth_bytes_per_month_limit=1024 * 1024 * 1024,
    )
    assert payload["allowed"] is True
    assert payload["margin_fraction"] == 0.1


def test_preflight_skips_not_specified_dimensions() -> None:
    payload = preflight_provider_usage(
        provider_id="fred",
        endpoint="series_observations",
        calendar_month="2026-11",
        unique_symbols=3,
        requests_hour=10,
        requests_day=12,
        bytes_estimated=4096,
        limits_verified=True,
        monthly_symbol_limit=0,
        requests_hour_limit=7200,
        requests_day_limit=0,
        bandwidth_bytes_per_month_limit=0,
    )
    assert payload["allowed"] is True
    assert payload["used_fraction"] == round(10 / 7200, 6)
    assert payload["constrained_dimensions"] == ["requests_hour"]
    assert payload["limits_not_specified"] == [
        "bandwidth_bytes_per_month",
        "monthly_symbols",
        "requests_day",
    ]


def test_preflight_blocks_hourly_dimension_above_90_percent() -> None:
    with pytest.raises(ProviderQuotaBlock) as exc_info:
        preflight_provider_usage(
            provider_id="fred",
            endpoint="series_observations",
            calendar_month="2026-11",
            unique_symbols=3,
            requests_hour=6481,
            requests_day=12,
            bytes_estimated=4096,
            limits_verified=True,
            monthly_symbol_limit=0,
            requests_hour_limit=7200,
            requests_day_limit=0,
            bandwidth_bytes_per_month_limit=0,
        )
    assert exc_info.value.code == "PROVIDER_QUOTA_BLOCKED"


def test_preflight_blocks_when_no_dimension_has_a_ceiling() -> None:
    with pytest.raises(ProviderQuotaBlock) as exc_info:
        preflight_provider_usage(
            provider_id="fred",
            endpoint="series_observations",
            calendar_month="2026-11",
            unique_symbols=3,
            requests_hour=10,
            requests_day=12,
            bytes_estimated=4096,
            limits_verified=True,
            monthly_symbol_limit=0,
            requests_hour_limit=0,
            requests_day_limit=0,
            bandwidth_bytes_per_month_limit=0,
        )
    assert exc_info.value.code == "PROVIDER_LIMIT_UNKNOWN"


def test_preflight_blocks_unknown_limit_even_when_verified() -> None:
    with pytest.raises(ProviderQuotaBlock) as exc_info:
        preflight_provider_usage(
            provider_id="tiingo",
            endpoint="eod",
            calendar_month="2026-11",
            unique_symbols=100,
            requests_hour=10,
            requests_day=100,
            bytes_estimated=1_000_000,
            limits_verified=True,
            monthly_symbol_limit=500,
            requests_hour_limit=None,
            requests_day_limit=1000,
            bandwidth_bytes_per_month_limit=1024,
        )
    assert exc_info.value.code == "PROVIDER_LIMIT_UNKNOWN"
