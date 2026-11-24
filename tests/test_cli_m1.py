from __future__ import annotations

import json
import sqlite3
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import pytest

from swingtrade.cli import build_parser, main
from swingtrade.storage.sqlite import init_db
from tests.m1_helpers import action_row, make_version, publish

T0 = datetime(2026, 1, 5, 12, 0, tzinfo=UTC)


def _json(text: str) -> dict[str, Any]:
    return json.loads(text.strip().splitlines()[-1])


def test_parser_exposes_only_read_only_m1_commands() -> None:
    parser = build_parser()
    actions = [action for action in parser._actions if getattr(action, "choices", None) is not None]
    commands = set(actions[0].choices)  # type: ignore[index]
    assert commands == {
        "validate-config",
        "init-db",
        "check-lock",
        "export-csv",
        "calendar-check",
        "schedule-plan",
        "datasets-verify",
    }


def test_calendar_check_reports_artifact(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["calendar-check", "--start", "2026-01-01", "--end", "2026-12-31"]) == 0
    payload = _json(capsys.readouterr().out)
    assert payload["status"] == "OK"
    assert payload["sessions"] > 200
    assert payload["early_closes"] >= 2
    assert len(str(payload["schedule_sha256"])) == 64
    assert payload["parity_role"] == "CONSISTENCY_NOT_INDEPENDENT"


def test_schedule_plan_never_executes(capsys: pytest.CaptureFixture[str]) -> None:
    now = "2026-03-09T19:25:00Z"
    assert main(["schedule-plan", "--date", "2026-03-09", "--now", now]) == 0
    payload = _json(capsys.readouterr().out)
    assert payload["executed"] is False
    assert payload["is_session"] is True
    steps = payload["steps"]
    assert len(steps) == 9
    decisions = {step["step"]: step["decision"] for step in steps}
    assert decisions["SIGNAL_BAR"] == "EXECUTE"
    assert decisions["DAILY_REPORT"] == "NOT_YET"


def test_schedule_plan_on_holiday_is_empty(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["schedule-plan", "--date", "2026-12-25"]) == 0
    payload = _json(capsys.readouterr().out)
    assert payload["is_session"] is False
    assert payload["steps"] == []


def test_schedule_plan_rejects_out_of_horizon(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["schedule-plan", "--date", "2031-01-02"]) == 2
    payload = _json(capsys.readouterr().err)
    assert payload["code"] == "CALENDAR_HORIZON_EXCEEDED"


def test_datasets_verify_detects_tampering(
    conn: sqlite3.Connection, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _, manifest = publish(
        conn,
        tmp_path,
        rows=[
            action_row(
                effective_session=date(2026, 1, 5),
                effective_at=T0,
                available_at=T0,
                ingested_at=T0,
            )
        ],
        versions=[
            make_version(
                logical_key={
                    "dataset": "corporate_actions",
                    "instrument_id": "ins_1",
                    "action": "SPLIT",
                },
                payload_sha256="a" * 64,
                available_at=T0,
                ingested_at=T0,
                effective_at=T0,
                effective_session=date(2026, 1, 5),
                version_key="vk-cli",
            )
        ],
        partition_key="2026",
        published_at=T0,
    )
    assert main(["datasets-verify", "--root", str(tmp_path)]) == 0
    payload = _json(capsys.readouterr().out)
    assert payload["manifests"] == 1

    partition = next(tmp_path.glob("corporate_actions/v1/2026/*.parquet"))
    with partition.open("ab") as handle:
        handle.write(b"tampered")
    assert main(["datasets-verify", "--root", str(tmp_path)]) == 2
    error = _json(capsys.readouterr().err)
    assert error["code"] == "PARTITION_CORRUPT"
    assert manifest.manifest_id


def test_init_db_reports_v2(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    db = tmp_path / "cli.db"
    init_db(db).close()
    assert main(["init-db", "--db", str(db)]) == 0
    payload = _json(capsys.readouterr().out)
    assert payload["user_version"] == 2


def test_python_dash_m_entry_point_works() -> None:
    import subprocess
    import sys

    completed = subprocess.run(
        [sys.executable, "-m", "swingtrade", "calendar-check", "--start", "2026-12-01"],
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert completed.returncode == 0
    payload = json.loads(completed.stdout.strip().splitlines()[-1])
    assert payload["status"] == "OK"
    assert payload["sessions"] > 0
