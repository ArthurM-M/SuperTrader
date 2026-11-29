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
