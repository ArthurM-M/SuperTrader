from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from swingtrade.cli import main
from swingtrade.storage.sqlite import SCHEMA_VERSION, init_db


def _json(text: str) -> dict[str, Any]:
    return json.loads(text.strip().splitlines()[-1])


def test_validate_config_ok(config_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["validate-config", "--config", str(config_path)]) == 0
    payload = _json(capsys.readouterr().out)
    assert payload["status"] == "OK"
    assert payload["mode"] == "paper"
    assert len(str(payload["semantic_hash"])) == 64
    assert len(str(payload["file_sha256"])) == 64


def test_validate_config_rejects_secret(
    valid_mapping: dict[str, Any],
    write_config,
    capsys: pytest.CaptureFixture[str],
    sentinel: str,
) -> None:
    valid_mapping["paper"]["campaign_label"] = f"ALPACA_PAPER_SECRET_KEY={sentinel}"
    path = write_config(valid_mapping)
    assert main(["validate-config", "--config", str(path)]) == 2
    captured = capsys.readouterr()
    payload = _json(captured.err)
    assert payload["status"] == "ERROR"
    assert payload["code"] == "CONFIG_SECRET_VALUE_DETECTED"
    assert sentinel not in captured.err


def test_init_db_is_idempotent_and_exports(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "trade.db"
    assert main(["init-db", "--db", str(db)]) == 0
    assert main(["init-db", "--db", str(db)]) == 0
    conn = init_db(db)
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
        count = conn.execute(
            "SELECT COUNT(*) FROM events WHERE event_type = 'DB_INITIALIZED'"
        ).fetchone()[0]
        assert count == 1
    finally:
        conn.close()

    out_dir = tmp_path / "csv"
    assert main(["export-csv", "--db", str(db), "--out-dir", str(out_dir)]) == 0
    payload = _json(capsys.readouterr().out)
    assert payload["status"] == "OK"
    assert sorted(Path(path).name for path in payload["files"]) == [
        "campaigns.csv",
        "events.csv",
        "experiments.csv",
    ]


def test_check_lock(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    path = tmp_path / "engine.lock"
    assert main(["check-lock", "--path", str(path)]) == 0
    assert _json(capsys.readouterr().out)["status"] == "OK"


@pytest.mark.m2b
def test_paper_order_test_dry_run_never_executes(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert (
        main(
            [
                "paper-order-test",
                "--symbol",
                "AAPL",
                "--side",
                "buy",
                "--qty",
                "0.1",
                "--limit-price",
                "209",
                "--approval-ref",
                "M2B-ORDER-001",
                "--client-order-id",
                "m2b-aapl-001",
            ]
        )
        == 0
    )
    payload = _json(capsys.readouterr().out)
    assert payload["status"] == "PLAN_ONLY"
    assert payload["executed"] is False
    assert payload["quote_preflight"]["feed"] == "IEX"
    assert payload["quote_preflight"]["max_age_seconds"] == 5
    assert payload["quote_preflight"]["regular_market_must_be_open"] is True


def test_unknown_command_exits() -> None:
    with pytest.raises(SystemExit):
        main(["submit-order"])


def test_export_missing_db_fails(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert (
        main(["export-csv", "--db", str(tmp_path / "missing.db"), "--out-dir", str(tmp_path)]) == 2
    )
    assert _json(capsys.readouterr().err)["code"] == "DB_NOT_FOUND"


@pytest.mark.m2c
def test_quota_preflight_unverified_blocks(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "trade.db"
    assert main(["init-db", "--db", str(db)]) == 0
    capsys.readouterr()
    assert (
        main(
            [
                "quota-preflight",
                "--db",
                str(db),
                "--provider",
                "tiingo",
                "--endpoint",
                "eod",
                "--month",
                "2026-11",
                "--unique-symbols",
                "100",
                "--requests-hour",
                "10",
                "--requests-day",
                "100",
                "--bytes-estimated",
                "1000000",
            ]
        )
        == 2
    )
    assert _json(capsys.readouterr().err)["code"] == "PROVIDER_LIMITS_UNVERIFIED"


@pytest.mark.m2c
def test_quota_verify_then_preflight_allows(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "trade.db"
    assert main(["init-db", "--db", str(db)]) == 0
    assert (
        main(
            [
                "quota-verify",
                "--db",
                str(db),
                "--provider",
                "tiingo",
                "--endpoint",
                "eod",
                "--plan",
                "free",
                "--monthly-symbol-limit",
                "500",
                "--requests-hour-limit",
                "50",
                "--requests-day-limit",
                "1000",
                "--bandwidth-bytes-per-month-limit",
                str(1024 * 1024 * 1024),
                "--verified-at",
                "2026-11-30T18:00:00Z",
                "--verified-url",
                "https://example.invalid/limits",
            ]
        )
        == 0
    )
    assert _json(capsys.readouterr().out)["status"] == "OK"
    assert (
        main(
            [
                "quota-preflight",
                "--db",
                str(db),
                "--provider",
                "tiingo",
                "--endpoint",
                "eod",
                "--month",
                "2026-11",
                "--unique-symbols",
                "450",
                "--requests-hour",
                "45",
                "--requests-day",
                "900",
                "--bytes-estimated",
                str(900 * 1024 * 1024),
            ]
        )
        == 0
    )
    payload = _json(capsys.readouterr().out)
    assert payload["allowed"] is True
    assert payload["plan"] == "free"
    assert payload["limits_verified_url"] == "https://example.invalid/limits"


@pytest.mark.m2c
def test_quota_preflight_without_db_fails(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert (
        main(
            [
                "quota-preflight",
                "--db",
                str(tmp_path / "missing.db"),
                "--provider",
                "tiingo",
                "--endpoint",
                "eod",
                "--month",
                "2026-11",
                "--unique-symbols",
                "1",
                "--requests-hour",
                "1",
                "--requests-day",
                "1",
                "--bytes-estimated",
                "1",
            ]
        )
        == 2
    )
    assert _json(capsys.readouterr().err)["code"] == "DB_NOT_FOUND"


@pytest.mark.m2c
def test_quota_usage_reports_empty_ledger(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "trade.db"
    assert main(["init-db", "--db", str(db)]) == 0
    assert main(["quota-usage", "--db", str(db)]) == 0
    payload = _json(capsys.readouterr().out)
    assert payload["status"] == "OK"
    assert payload["count"] == 0


@pytest.mark.m2c
def test_quota_verify_not_specified_then_preflight_allows(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    db = tmp_path / "trade.db"
    assert main(["init-db", "--db", str(db)]) == 0
    capsys.readouterr()
    assert (
        main(
            [
                "quota-verify",
                "--db",
                str(db),
                "--provider",
                "fred",
                "--endpoint",
                "series_observations",
                "--plan",
                "free",
                "--monthly-symbol-limit",
                "0",
                "--requests-hour-limit",
                "7200",
                "--requests-day-limit",
                "0",
                "--bandwidth-bytes-per-month-limit",
                "0",
                "--verified-at",
                "2026-11-30T00:00:00Z",
                "--verified-url",
                "https://fredaccount.stlouisfed.org/",
                "--note",
                "FRED sem teto mensal/diario/banda; 120 req/min v1",
            ]
        )
        == 0
    )
    assert _json(capsys.readouterr().out)["status"] == "OK"
    assert (
        main(
            [
                "quota-preflight",
                "--db",
                str(db),
                "--provider",
                "fred",
                "--endpoint",
                "series_observations",
                "--month",
                "2026-11",
                "--unique-symbols",
                "3",
                "--requests-hour",
                "10",
                "--requests-day",
                "12",
                "--bytes-estimated",
                "4096",
            ]
        )
        == 0
    )
    payload = _json(capsys.readouterr().out)
    assert payload["allowed"] is True
    assert payload["limits_not_specified"] == [
        "bandwidth_bytes_per_month",
        "monthly_symbols",
        "requests_day",
    ]
