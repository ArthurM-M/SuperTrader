from __future__ import annotations

import sqlite3
from datetime import datetime
from pathlib import Path

import pytest

from swingtrade.storage.csv_io import (
    CsvContractError,
    export_all,
    read_table_csv,
    write_table_csv,
)
from swingtrade.storage.ledger import ExperimentRecord, append_experiment

EXPECTED_HEADER = (
    "run_id,run_type,timestamp,commit,config_hash,data_manifest_hash,"
    "hypothesis_hash,trial_class,fidelity,data_quality,oos_inspected,"
    "daily_returns_hash,sharpe_daily,n_trades,notes"
)

SPECIAL_STRINGS = [
    r"\N",
    r"\\N",
    "",
    "a,b",
    'a"b',
    "a\nb",
    "  espaços  ",
    "ação",
    "texto simples",
]


def _experiment(now: datetime, run_id: str, notes: str | None) -> ExperimentRecord:
    return ExperimentRecord(
        run_id=run_id,
        run_type="dev",
        timestamp=now,
        commit="abc",
        config_hash="cfg",
        data_manifest_hash="NONE",
        hypothesis_hash="h1",
        trial_class="HYPOTHESIS",
        fidelity="NONE",
        data_quality="DEV",
        oos_inspected=False,
        sharpe_daily=1.25,
        n_trades=3,
        notes=notes,
    )


def _expected_rows(conn: sqlite3.Connection) -> list[dict[str, object]]:
    rows = conn.execute("SELECT * FROM experiments ORDER BY run_id").fetchall()
    return [
        {
            "run_id": row["run_id"],
            "run_type": row["run_type"],
            "timestamp": row["timestamp"],
            "commit": row["commit"],
            "config_hash": row["config_hash"],
            "data_manifest_hash": row["data_manifest_hash"],
            "hypothesis_hash": row["hypothesis_hash"],
            "trial_class": row["trial_class"],
            "fidelity": row["fidelity"],
            "data_quality": row["data_quality"],
            "oos_inspected": bool(row["oos_inspected"]),
            "daily_returns_hash": row["daily_returns_hash"],
            "sharpe_daily": row["sharpe_daily"],
            "n_trades": row["n_trades"],
            "notes": row["notes"],
        }
        for row in rows
    ]


def test_roundtrip_with_special_strings(
    conn: sqlite3.Connection,
    now: datetime,
    tmp_path: Path,
) -> None:
    for index, text in enumerate(SPECIAL_STRINGS):
        append_experiment(conn, _experiment(now, f"run-{index:02d}", text))
    append_experiment(conn, _experiment(now, "run-null", None))

    path = write_table_csv(conn, "experiments", tmp_path / "experiments.csv")
    records = read_table_csv(path, "experiments")
    assert records == _expected_rows(conn)


def test_null_token_is_unquoted_and_literal_is_escaped(
    conn: sqlite3.Connection,
    now: datetime,
    tmp_path: Path,
) -> None:
    append_experiment(conn, _experiment(now, "run-null", None))
    append_experiment(conn, _experiment(now, "run-literal", r"\N"))
    path = write_table_csv(conn, "experiments", tmp_path / "experiments.csv")
    text = path.read_text(encoding="utf-8")
    assert r",\N" in text
    assert r'"\\N"' in text


def test_export_is_byte_identical(
    conn: sqlite3.Connection,
    now: datetime,
    tmp_path: Path,
) -> None:
    append_experiment(conn, _experiment(now, "run-1", "texto"))
    first = write_table_csv(conn, "experiments", tmp_path / "a.csv")
    second = write_table_csv(conn, "experiments", tmp_path / "b.csv")
    assert first.read_bytes() == second.read_bytes()


def test_export_is_sorted_by_primary_key(
    conn: sqlite3.Connection,
    now: datetime,
    tmp_path: Path,
) -> None:
    append_experiment(conn, _experiment(now, "run-z", "z"))
    append_experiment(conn, _experiment(now, "run-a", "a"))
    path = write_table_csv(conn, "experiments", tmp_path / "experiments.csv")
    lines = path.read_text(encoding="utf-8").splitlines()
    assert '"run-a"' in lines[1]
    assert '"run-z"' in lines[2]


def test_empty_table_has_header(conn: sqlite3.Connection, tmp_path: Path) -> None:
    path = write_table_csv(conn, "experiments", tmp_path / "experiments.csv")
    assert path.read_text(encoding="utf-8").splitlines() == [EXPECTED_HEADER]


def test_export_all(conn: sqlite3.Connection, tmp_path: Path) -> None:
    paths = export_all(conn, tmp_path / "csv")
    assert [path.name for path in paths] == ["campaigns.csv", "events.csv", "experiments.csv"]


def test_non_finite_float_is_rejected(conn: sqlite3.Connection, tmp_path: Path) -> None:
    conn.execute(
        """
        INSERT INTO experiments (
            run_id, run_type, timestamp, "commit", config_hash, data_manifest_hash,
            hypothesis_hash, trial_class, fidelity, data_quality, oos_inspected,
            sharpe_daily
        ) VALUES ('run-inf', 'dev', '2026-10-24T12:00:00.000000Z', 'abc', 'cfg',
                  'NONE', 'h1', 'HYPOTHESIS', 'NONE', 'DEV', 0, 9e999)
        """
    )
    with pytest.raises(CsvContractError) as exc_info:
        write_table_csv(conn, "experiments", tmp_path / "experiments.csv")
    assert exc_info.value.code == "CSV_NON_FINITE_FLOAT"
