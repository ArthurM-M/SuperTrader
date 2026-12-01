from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import datetime
from pathlib import Path

import pytest

from swingtrade.storage.ledger import (
    ExperimentRecord,
    append_experiment,
    record_db_initialized,
)
from swingtrade.storage.sqlite import SCHEMA_VERSION, SchemaError, init_db, open_db


def _experiment(now: datetime, **overrides: object) -> ExperimentRecord:
    data: dict[str, object] = {
        "run_id": "run-1",
        "run_type": "dev",
        "timestamp": now,
        "commit": "abc123",
        "config_hash": "cfg",
        "data_manifest_hash": "NONE",
        "hypothesis_hash": "h1",
        "trial_class": "HYPOTHESIS",
        "fidelity": "NONE",
        "data_quality": "DEV",
        "oos_inspected": False,
    }
    data.update(overrides)
    return ExperimentRecord(**data)  # type: ignore[arg-type]


def test_user_version_is_canonical(conn: sqlite3.Connection) -> None:
    assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    tables = {
        row[0]
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )
    }
    assert tables == {
        "campaigns",
        "events",
        "experiments",
        "sequences",
        "dataset_publications",
        "ingest_ledger",
        "instruments",
        "instrument_aliases",
        "symbol_history",
        "instrument_links",
        "schedule_transitions",
        "provider_usage",
        "provider_limits",
    }
    assert "schema_meta" not in tables


def test_no_dsr_view(conn: sqlite3.Connection) -> None:
    views = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='view'")}
    assert "v_dsr_trials" not in views


def test_wal_and_foreign_keys(conn: sqlite3.Connection) -> None:
    assert conn.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_init_is_idempotent(db_path: Path) -> None:
    first = init_db(db_path)
    first.close()
    second = init_db(db_path)
    try:
        assert second.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    finally:
        second.close()


def test_partial_database_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "partial.db"
    raw = sqlite3.connect(path)
    raw.execute("CREATE TABLE foo (id INTEGER)")
    raw.commit()
    raw.close()
    with pytest.raises(SchemaError) as exc_info:
        init_db(path)
    assert exc_info.value.code == "SCHEMA_PARTIAL_OR_FOREIGN"


def test_newer_database_is_rejected(db_path: Path) -> None:
    conn = init_db(db_path)
    conn.execute("PRAGMA user_version = 4")
    conn.close()
    with pytest.raises(SchemaError) as exc_info:
        init_db(db_path)
    assert exc_info.value.code == "SCHEMA_NEWER_THAN_CODE"


def test_negative_version_has_no_migration(db_path: Path) -> None:
    conn = init_db(db_path)
    conn.execute("PRAGMA user_version = -1")
    conn.close()
    with pytest.raises(SchemaError) as exc_info:
        init_db(db_path)
    assert exc_info.value.code == "SCHEMA_MIGRATION_MISSING"


@pytest.mark.parametrize("table", ["campaigns", "events", "experiments"])
def test_append_only_triggers(conn: sqlite3.Connection, table: str, now: datetime) -> None:
    if table == "campaigns":
        conn.execute(
            """
            INSERT INTO campaigns (
                campaign_id, label, mode, registered_at_utc, config_hash,
                commit_sha, strategy_orders_enabled
            ) VALUES ('c1', 'teste', 'paper', '2026-10-24T12:00:00.000000Z', 'cfg', 'abc', 0)
            """
        )
    elif table == "events":
        conn.execute(
            """
            INSERT INTO events (
                event_id, timestamp_utc, event_type, severity, payload_json, record_hash
            ) VALUES ('e1', '2026-10-24T12:00:00.000000Z', 'TEST', 'INFO', '{}', 'hash')
            """
        )
    else:
        append_experiment(conn, _experiment(now))
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(f"UPDATE {table} SET rowid = rowid")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(f"DELETE FROM {table}")


def test_db_initialized_event(conn: sqlite3.Connection, now: datetime) -> None:
    record_db_initialized(conn, app_version="0.1.0", timestamp_utc=now)
    row = conn.execute(
        "SELECT payload_json, record_hash FROM events WHERE event_type = 'DB_INITIALIZED'"
    ).fetchone()
    assert row is not None
    expected = hashlib.sha256(row["payload_json"].encode("utf-8")).hexdigest()
    assert row["record_hash"] == expected
    assert json.loads(row["payload_json"]) == {"app_version": "0.1.0"}


def test_open_db_is_wal(tmp_path: Path) -> None:
    conn = open_db(tmp_path / "wal.db")
    try:
        assert conn.execute("PRAGMA journal_mode").fetchone()[0].lower() == "wal"
    finally:
        conn.close()
