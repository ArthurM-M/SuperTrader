"""Conexão SQLite, versão canônica via PRAGMA user_version e schema v1."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

SCHEMA_VERSION = 1

_EXPECTED_TABLES = frozenset({"campaigns", "events", "experiments"})
_EXPECTED_TRIGGERS = frozenset(
    {
        "campaigns_no_update",
        "campaigns_no_delete",
        "events_no_update",
        "events_no_delete",
        "experiments_no_update",
        "experiments_no_delete",
    }
)
_EXPECTED_INDEXES = frozenset(
    {
        "idx_events_timestamp",
        "idx_events_type",
        "idx_events_campaign",
        "idx_experiments_hypothesis",
        "idx_experiments_run_type",
        "idx_experiments_trial_class",
    }
)
_SCHEMA_PATH = Path(__file__).with_name("schema.sql")


class SchemaError(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


def open_db(path: str | Path) -> sqlite3.Connection:
    db_path = Path(path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path, isolation_level=None)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA busy_timeout = 5000")
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA synchronous = FULL")
    return conn


def _user_version(conn: sqlite3.Connection) -> int:
    row = conn.execute("PRAGMA user_version").fetchone()
    assert row is not None
    return int(row[0])


def _master_names(conn: sqlite3.Connection, kind: str) -> set[str]:
    rows = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = ? AND name NOT LIKE 'sqlite_%'",
        (kind,),
    ).fetchall()
    return {str(row[0]) for row in rows}


def _validate_schema(conn: sqlite3.Connection) -> None:
    tables = _master_names(conn, "table")
    if tables != set(_EXPECTED_TABLES):
        raise SchemaError(
            "SCHEMA_PARTIAL_OR_FOREIGN",
            "conjunto de tabelas diferente do schema v1",
        )
    triggers = _master_names(conn, "trigger")
    if not set(_EXPECTED_TRIGGERS).issubset(triggers):
        raise SchemaError("SCHEMA_INCOMPLETE", "triggers append-only ausentes")
    indexes = _master_names(conn, "index")
    if not set(_EXPECTED_INDEXES).issubset(indexes):
        raise SchemaError("SCHEMA_INCOMPLETE", "índices esperados ausentes")


def init_db(path: str | Path) -> sqlite3.Connection:
    """Inicializa o schema v1 de forma idempotente e falha fechado."""
    conn = open_db(path)
    try:
        version = _user_version(conn)
        tables = _master_names(conn, "table")

        if version == 0:
            if tables:
                raise SchemaError(
                    "SCHEMA_PARTIAL_OR_FOREIGN",
                    "banco sem user_version, mas com tabelas existentes",
                )
            conn.executescript(_SCHEMA_PATH.read_text(encoding="utf-8"))
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
            _validate_schema(conn)
        elif version == SCHEMA_VERSION:
            _validate_schema(conn)
        elif version > SCHEMA_VERSION:
            raise SchemaError("SCHEMA_NEWER_THAN_CODE", "banco mais novo que o código")
        else:
            raise SchemaError(
                "SCHEMA_MIGRATION_MISSING",
                "não existe migração para a versão encontrada",
            )
    except Exception:
        conn.close()
        raise
    return conn


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[None]:
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
    except Exception:
        conn.execute("ROLLBACK")
        raise
    else:
        conn.execute("COMMIT")
