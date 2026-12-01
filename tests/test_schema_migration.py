from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest

from swingtrade.storage.sqlite import SCHEMA_VERSION, SchemaError, init_db

FIXTURE = Path(__file__).with_name("fixtures").joinpath("schema_v1.sql")
NEW_TABLES = {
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


def _create_v1(path: Path, *, extra_table: str | None = None) -> None:
    conn = sqlite3.connect(path, isolation_level=None)
    try:
        conn.executescript(FIXTURE.read_text(encoding="utf-8"))
        if extra_table:
            conn.execute(f"CREATE TABLE {extra_table} (id INTEGER)")
        conn.execute("PRAGMA user_version = 1")
    finally:
        conn.close()


def _tables(conn: sqlite3.Connection) -> set[str]:
    return {
        str(row[0])
        for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )
    }


def test_fresh_database_is_v3_with_all_tables(db_path: Path) -> None:
    conn = init_db(db_path)
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION == 3
        assert NEW_TABLES.issubset(_tables(conn))
        sequences = dict(conn.execute("SELECT name, next_value FROM sequences").fetchall())
        assert sequences == {
            "ingest_seq": 1,
            "publication_id": 1,
            "provider_usage_seq": 1,
            "provider_limits_seq": 1,
        }
    finally:
        conn.close()


def test_v1_migrates_and_preserves_m0_data(db_path: Path) -> None:
    _create_v1(db_path)
    raw = sqlite3.connect(db_path, isolation_level=None)
    raw.execute(
        "INSERT INTO campaigns (campaign_id, label, mode, registered_at_utc, config_hash,"
        " commit_sha, strategy_orders_enabled) VALUES ('c1', 'legacy', 'paper',"
        " '2026-01-01T00:00:00.000000Z', 'cfg', 'abc', 0)"
    )
    raw.close()

    conn = init_db(db_path)
    try:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
        assert NEW_TABLES.issubset(_tables(conn))
        row = conn.execute("SELECT label FROM campaigns WHERE campaign_id = 'c1'").fetchone()
        assert row[0] == "legacy"
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute("UPDATE campaigns SET label = 'x'")
        triggers = {
            str(row[0])
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='trigger'"
                " AND name LIKE 'ingest_ledger_%'"
            )
        }
        assert triggers == {"ingest_ledger_no_update", "ingest_ledger_no_delete"}
    finally:
        conn.close()


def test_v2_is_idempotent(db_path: Path) -> None:
    first = init_db(db_path)
    first.close()
    second = init_db(db_path)
    try:
        assert second.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    finally:
        second.close()


def test_v2_migrates_to_v3(db_path: Path) -> None:
    conn = init_db(db_path)
    conn.execute("DROP TABLE provider_usage")
    conn.execute("DROP TABLE provider_limits")
    conn.execute(
        "DELETE FROM sequences WHERE name IN ('provider_usage_seq', 'provider_limits_seq')"
    )
    conn.execute("PRAGMA user_version = 2")
    conn.close()

    migrated = init_db(db_path)
    try:
        assert migrated.execute("PRAGMA user_version").fetchone()[0] == 3
        assert migrated.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='provider_usage'"
        ).fetchone()
        assert migrated.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='provider_limits'"
        ).fetchone()
        assert (
            migrated.execute(
                "SELECT next_value FROM sequences WHERE name='provider_usage_seq'"
            ).fetchone()[0]
            == 1
        )
        assert (
            migrated.execute(
                "SELECT next_value FROM sequences WHERE name='provider_limits_seq'"
            ).fetchone()[0]
            == 1
        )
    finally:
        migrated.close()


def test_failed_migration_rolls_back(db_path: Path) -> None:
    _create_v1(db_path, extra_table="instruments")
    with pytest.raises(SchemaError) as exc_info:
        init_db(db_path)
    assert exc_info.value.code == "SCHEMA_MIGRATION_FAILED"

    raw = sqlite3.connect(db_path)
    try:
        assert raw.execute("PRAGMA user_version").fetchone()[0] == 1
        assert "dataset_publications" not in _tables(raw)
    finally:
        raw.close()


def test_future_version_is_rejected(db_path: Path) -> None:
    conn = init_db(db_path)
    conn.execute("PRAGMA user_version = 4")
    conn.close()
    with pytest.raises(SchemaError) as exc_info:
        init_db(db_path)
    assert exc_info.value.code == "SCHEMA_NEWER_THAN_CODE"


def test_unknown_intermediate_version_has_no_migration(db_path: Path) -> None:
    _create_v1(db_path)
    raw = sqlite3.connect(db_path, isolation_level=None)
    raw.execute("PRAGMA user_version = 0")
    raw.close()
    with pytest.raises(SchemaError) as exc_info:
        init_db(db_path)
    assert exc_info.value.code == "SCHEMA_PARTIAL_OR_FOREIGN"
