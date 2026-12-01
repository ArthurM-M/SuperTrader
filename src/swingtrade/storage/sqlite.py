"""Conexão SQLite, versão canônica via PRAGMA user_version e schema v3."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

SCHEMA_VERSION = 3

_EXPECTED_TABLES = frozenset(
    {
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
)
_EXPECTED_TRIGGERS = frozenset(
    {
        "campaigns_no_update",
        "campaigns_no_delete",
        "events_no_update",
        "events_no_delete",
        "experiments_no_update",
        "experiments_no_delete",
        "dataset_publications_no_update",
        "dataset_publications_no_delete",
        "ingest_ledger_no_update",
        "ingest_ledger_no_delete",
        "instruments_no_update",
        "instruments_no_delete",
        "instrument_aliases_no_update",
        "instrument_aliases_no_delete",
        "symbol_history_no_update",
        "symbol_history_no_delete",
        "instrument_links_no_update",
        "instrument_links_no_delete",
        "schedule_transitions_no_update",
        "schedule_transitions_no_delete",
        "provider_usage_no_update",
        "provider_usage_no_delete",
        "provider_limits_no_update",
        "provider_limits_no_delete",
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
        "ux_dataset_publications_root",
        "ux_dataset_publications_child",
        "idx_dataset_publications_published",
        "idx_ingest_ledger_logical",
        "idx_ingest_ledger_dataset",
        "idx_ingest_ledger_manifest",
        "ux_instrument_aliases_strong",
        "ux_instrument_aliases_weak",
        "idx_instrument_aliases_instrument",
        "idx_instrument_links_from",
        "ux_schedule_claim",
        "ux_schedule_terminal",
        "ux_schedule_attempt_start",
        "ux_schedule_attempt_outcome",
        "idx_schedule_session",
        "idx_provider_usage_month",
        "idx_provider_usage_verified",
        "idx_provider_limits_provider",
        "ux_provider_limits_verified",
    }
)
_SCHEMA_PATH = Path(__file__).with_name("schema.sql")
_MIGRATION_V1_TO_V2 = Path(__file__).with_name("migrations").joinpath("v1_to_v2.sql")
_MIGRATION_V2_TO_V3 = Path(__file__).with_name("migrations").joinpath("v2_to_v3.sql")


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


def _migrate_v1_to_v2(conn: sqlite3.Connection) -> None:
    tables = _master_names(conn, "table")
    required = {"campaigns", "events", "experiments"}
    if not required.issubset(tables):
        raise SchemaError(
            "SCHEMA_PARTIAL_OR_FOREIGN",
            "banco v1 não contém as tabelas normativas do M0",
        )
    if not _MIGRATION_V1_TO_V2.is_file():
        raise SchemaError("SCHEMA_MIGRATION_MISSING", "arquivo de migração v1->v2 ausente")
    try:
        conn.executescript(_MIGRATION_V1_TO_V2.read_text(encoding="utf-8"))
    except sqlite3.Error as exc:
        raise SchemaError("SCHEMA_MIGRATION_FAILED", "falha ao migrar v1 para v2") from exc
    if _user_version(conn) != 2:
        raise SchemaError("SCHEMA_MIGRATION_FAILED", "user_version não avançou para v2")


def _migrate_v2_to_v3(conn: sqlite3.Connection) -> None:
    if not _MIGRATION_V2_TO_V3.is_file():
        raise SchemaError("SCHEMA_MIGRATION_MISSING", "arquivo de migração v2->v3 ausente")
    try:
        conn.executescript(_MIGRATION_V2_TO_V3.read_text(encoding="utf-8"))
    except sqlite3.Error as exc:
        raise SchemaError("SCHEMA_MIGRATION_FAILED", "falha ao migrar v2 para v3") from exc
    if _user_version(conn) != SCHEMA_VERSION:
        raise SchemaError("SCHEMA_MIGRATION_FAILED", "user_version não avançou para v3")


def init_db(path: str | Path) -> sqlite3.Connection:
    """Inicializa v3 ou migra v1/v2 de forma atômica; falha fechado nas demais versões."""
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
        elif version == 1:
            _migrate_v1_to_v2(conn)
            _migrate_v2_to_v3(conn)
            _validate_schema(conn)
        elif version == 2:
            _migrate_v2_to_v3(conn)
            _validate_schema(conn)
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
