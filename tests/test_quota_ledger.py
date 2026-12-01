from __future__ import annotations

import sqlite3

import pytest

from swingtrade.storage.quota_ledger import (
    QuotaLedgerError,
    append_usage,
    latest_verified_limits,
    record_limits,
)


@pytest.mark.m2c
def test_usage_is_append_only_and_normalizes_symbols(conn: sqlite3.Connection) -> None:
    usage = append_usage(
        conn,
        provider_id="tiingo",
        endpoint="eod",
        calendar_month="2026-11",
        symbols=[" aapl ", "AAPL", "msft"],
        requests_hour=2,
        requests_day=3,
        bytes_observed=1024,
        limit_errors=0,
        limits_verified_at="2026-11-30T18:00:00Z",
        limits_verified_url="https://example.invalid/limits",
        plan="free",
    )
    assert usage.unique_symbols == 2
    row = conn.execute(
        "SELECT provider_id, unique_symbols, record_hash FROM provider_usage"
    ).fetchone()
    assert row is not None
    assert row["provider_id"] == "tiingo"
    assert row["unique_symbols"] == 2
    assert len(row["record_hash"]) == 64

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE provider_usage SET unique_symbols = 99")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM provider_usage")


@pytest.mark.m2c
def test_usage_rejects_invalid_payload(conn: sqlite3.Connection) -> None:
    with pytest.raises(QuotaLedgerError) as exc_info:
        append_usage(
            conn,
            provider_id="",
            endpoint="eod",
            calendar_month="2026-11",
            symbols=["AAPL"],
            requests_hour=1,
            requests_day=1,
            bytes_observed=1,
            limit_errors=0,
            limits_verified_at=None,
            limits_verified_url=None,
            plan="free",
        )
    assert exc_info.value.code == "PROVIDER_USAGE_INVALID"


@pytest.mark.m2c
def test_limits_are_append_only_and_latest_wins(conn: sqlite3.Connection) -> None:
    first = record_limits(
        conn,
        provider_id="tiingo",
        endpoint="eod",
        plan="free",
        monthly_symbol_limit=500,
        requests_hour_limit=50,
        requests_day_limit=1000,
        bandwidth_bytes_per_month_limit=1024 * 1024 * 1024,
        verified_at="2026-11-30T18:00:00Z",
        verified_url="https://example.invalid/limits",
    )
    assert first.limits_seq == 1
    assert len(first.record_hash) == 64

    second = record_limits(
        conn,
        provider_id="tiingo",
        endpoint="eod",
        plan="starter",
        monthly_symbol_limit=1000,
        requests_hour_limit=100,
        requests_day_limit=2000,
        bandwidth_bytes_per_month_limit=2 * 1024 * 1024 * 1024,
        verified_at="2026-12-01T18:00:00Z",
        verified_url="https://example.invalid/limits-v2",
        note="nova evidência",
    )
    assert second.limits_seq == 2

    latest = latest_verified_limits(conn, provider_id="tiingo", endpoint="eod")
    assert latest is not None
    assert latest.plan == "starter"
    assert latest.monthly_symbol_limit == 1000
    assert latest.verified_url == "https://example.invalid/limits-v2"
    assert latest_verified_limits(conn, provider_id="tiingo", endpoint="other") is None

    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE provider_limits SET monthly_symbol_limit = 9")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM provider_limits")


@pytest.mark.m2c
def test_limits_allow_not_specified_dimensions_with_note(conn: sqlite3.Connection) -> None:
    record = record_limits(
        conn,
        provider_id="fred",
        endpoint="series_observations",
        plan="free",
        monthly_symbol_limit=0,
        requests_hour_limit=7200,
        requests_day_limit=0,
        bandwidth_bytes_per_month_limit=0,
        verified_at="2026-11-30T00:00:00Z",
        verified_url="https://fredaccount.stlouisfed.org/",
        note="FRED nao documenta teto mensal/diario/banda; 120 req/min v1 -> 7200 req/h",
    )
    assert record.monthly_symbol_limit == 0
    assert len(record.record_hash) == 64

    latest = latest_verified_limits(conn, provider_id="fred", endpoint="series_observations")
    assert latest is not None
    assert latest.monthly_symbol_limit == 0
    assert latest.requests_hour_limit == 7200
    assert latest.requests_day_limit == 0
    assert latest.bandwidth_bytes_per_month_limit == 0
    assert latest.plan == "free"


@pytest.mark.m2c
def test_limits_reject_invalid_payload(conn: sqlite3.Connection) -> None:
    with pytest.raises(QuotaLedgerError) as exc_info:
        record_limits(
            conn,
            provider_id="tiingo",
            endpoint="eod",
            plan="free",
            monthly_symbol_limit=-1,
            requests_hour_limit=50,
            requests_day_limit=1000,
            bandwidth_bytes_per_month_limit=1024,
            verified_at="2026-11-30T18:00:00Z",
            verified_url="https://example.invalid/limits",
        )
    assert exc_info.value.code == "PROVIDER_LIMITS_INVALID"

    with pytest.raises(QuotaLedgerError) as exc_info:
        record_limits(
            conn,
            provider_id="fred",
            endpoint="series_observations",
            plan="free",
            monthly_symbol_limit=0,
            requests_hour_limit=7200,
            requests_day_limit=0,
            bandwidth_bytes_per_month_limit=0,
            verified_at="2026-11-30T18:00:00Z",
            verified_url="https://example.invalid/limits",
        )
    assert exc_info.value.code == "PROVIDER_LIMITS_INVALID"

    with pytest.raises(QuotaLedgerError) as exc_info:
        record_limits(
            conn,
            provider_id="fred",
            endpoint="series_observations",
            plan="free",
            monthly_symbol_limit=0,
            requests_hour_limit=0,
            requests_day_limit=0,
            bandwidth_bytes_per_month_limit=0,
            verified_at="2026-11-30T18:00:00Z",
            verified_url="https://example.invalid/limits",
            note="nenhuma dimensao tem teto",
        )
    assert exc_info.value.code == "PROVIDER_LIMITS_INVALID"

    with pytest.raises(QuotaLedgerError) as exc_info:
        record_limits(
            conn,
            provider_id="tiingo",
            endpoint="eod",
            plan="free",
            monthly_symbol_limit=500,
            requests_hour_limit=50,
            requests_day_limit=1000,
            bandwidth_bytes_per_month_limit=1024,
            verified_at="",
            verified_url="https://example.invalid/limits",
        )
    assert exc_info.value.code == "PROVIDER_LIMITS_INVALID"
