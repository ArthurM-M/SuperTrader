"""CLI mínima do M0. Não existe comando de ordem, compra ou venda."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections.abc import Sequence
from pathlib import Path

from swingtrade import __version__
from swingtrade.config import load_config
from swingtrade.config.errors import ConfigError
from swingtrade.core.lock import InstanceLock, InstanceLockError
from swingtrade.core.time import utc_now
from swingtrade.storage.csv_io import CsvContractError, export_all
from swingtrade.storage.ledger import LedgerError, record_db_initialized
from swingtrade.storage.sqlite import SchemaError, init_db


class CliError(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="swingtrade")
    subparsers = parser.add_subparsers(dest="command", required=True)

    validate = subparsers.add_parser("validate-config", help="valida a configuração M0")
    validate.add_argument("--config", default="config.yaml")

    init = subparsers.add_parser("init-db", help="inicializa o SQLite canônico")
    init.add_argument("--config", default="config.yaml")
    init.add_argument("--db", default=None)

    check = subparsers.add_parser("check-lock", help="testa o lock de instância")
    check.add_argument("--path", default="data/engine.lock")

    export = subparsers.add_parser("export-csv", help="exporta o ledger para CSV")
    export.add_argument("--db", required=True)
    export.add_argument("--out-dir", required=True)

    return parser


def _print(payload: dict[str, object], *, error: bool = False) -> None:
    stream = sys.stderr if error else sys.stdout
    stream.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")


def _resolve_db(config_path: Path, configured: str | None) -> Path:
    loaded = load_config(config_path)
    root = Path(loaded.config.app.project_root)
    if not root.is_absolute():
        root = config_path.parent / root
    db_path = Path(configured or loaded.config.data.sqlite_db)
    if db_path.is_absolute():
        return db_path
    return root / db_path


def _cmd_validate(args: argparse.Namespace) -> int:
    loaded = load_config(Path(args.config))
    _print(
        {
            "status": "OK",
            "mode": loaded.config.app.mode,
            "file_sha256": loaded.file_sha256,
            "semantic_hash": loaded.semantic_hash,
            "campaign_enabled": loaded.config.paper.campaign_enabled,
            "strategy_orders_enabled": loaded.config.paper.strategy_orders_enabled,
        }
    )
    return 0


def _cmd_init_db(args: argparse.Namespace) -> int:
    db_path = Path(args.db) if args.db is not None else _resolve_db(Path(args.config), None)
    conn = init_db(db_path)
    try:
        already = conn.execute(
            "SELECT 1 FROM events WHERE event_type = 'DB_INITIALIZED' LIMIT 1"
        ).fetchone()
        if already is None:
            record_db_initialized(conn, app_version=__version__, timestamp_utc=utc_now())
        version = conn.execute("PRAGMA user_version").fetchone()[0]
    finally:
        conn.close()
    _print({"status": "OK", "db": str(db_path), "user_version": int(version)})
    return 0


def _cmd_check_lock(args: argparse.Namespace) -> int:
    lock = InstanceLock(Path(args.path))
    try:
        lock.acquire()
    finally:
        lock.release()
    _print({"status": "OK", "lock": str(args.path)})
    return 0


def _cmd_export_csv(args: argparse.Namespace) -> int:
    db_path = Path(args.db)
    if not db_path.is_file():
        raise CliError("DB_NOT_FOUND", "banco inexistente")
    conn = init_db(db_path)
    try:
        paths = export_all(conn, Path(args.out_dir))
    finally:
        conn.close()
    _print({"status": "OK", "files": [str(path) for path in paths]})
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    handlers = {
        "validate-config": _cmd_validate,
        "init-db": _cmd_init_db,
        "check-lock": _cmd_check_lock,
        "export-csv": _cmd_export_csv,
    }
    try:
        return handlers[args.command](args)
    except (
        ConfigError,
        LedgerError,
        SchemaError,
        CsvContractError,
        InstanceLockError,
        CliError,
    ) as exc:
        code = getattr(exc, "code", "CLI_ERROR")
        _print({"status": "ERROR", "code": code, "message": str(exc)}, error=True)
        return 2
    except sqlite3.Error as exc:
        _print({"status": "ERROR", "code": "SQLITE_ERROR", "message": str(exc)}, error=True)
        return 2
    except OSError as exc:
        _print({"status": "ERROR", "code": "OS_ERROR", "message": str(exc)}, error=True)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
