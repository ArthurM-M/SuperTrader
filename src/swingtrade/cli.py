"""CLI de diagnóstico, persistência e teste Paper controlado."""

from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from collections.abc import Sequence
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

from swingtrade import __version__
from swingtrade.broker.client import build_paper_client, build_paper_data_client
from swingtrade.broker.controlled_order import (
    ControlledOrderError,
    ControlledOrderPlan,
    cancel_controlled_order,
    submit_controlled_order,
    validate_controlled_order,
)
from swingtrade.broker.errors import BrokerError
from swingtrade.broker.report import build_readonly_report
from swingtrade.config import load_config
from swingtrade.config.errors import ConfigError
from swingtrade.core.execution import controls_from_config
from swingtrade.core.lock import InstanceLock, InstanceLockError
from swingtrade.core.time import parse_iso_utc, utc_now
from swingtrade.data.calendar import (
    CALENDAR_END,
    CALENDAR_START,
    CalendarError,
    TradingCalendar,
    verify_calendar_artifact,
)
from swingtrade.data.quota import ProviderQuotaBlock, preflight_provider_usage
from swingtrade.error_catalog import CatalogError, catalog_payload
from swingtrade.schedule.steps import plan_payload, plan_session
from swingtrade.status import (
    PROJECT_STATE_FILE,
    ProjectStateError,
    build_doctor,
    build_status,
    build_verification_plan,
    config_diagnostics,
    load_project_state,
    load_verified_state,
    next_milestone_payload,
    render_human,
    resolve_db_path,
    verify_project_state,
)
from swingtrade.storage.csv_io import CsvContractError, export_all
from swingtrade.storage.ledger import LedgerError, record_db_initialized
from swingtrade.storage.manifest import ManifestError, load_manifest
from swingtrade.storage.parquet import ParquetError, partition_dir, verify_partition
from swingtrade.storage.quota_ledger import (
    QuotaLedgerError,
    latest_verified_limits,
    record_limits,
)
from swingtrade.storage.sqlite import SchemaError, init_db

# Comandos expostos. `test_cli` garante que o parser e esta lista permanecem
# idênticos; `paper-order-test` só muta ordem quando recebe --execute após
# autorização humana explícita.
COMMAND_NAMES: tuple[str, ...] = (
    "validate-config",
    "init-db",
    "check-lock",
    "paper-account",
    "paper-order-test",
    "export-csv",
    "calendar-check",
    "schedule-plan",
    "datasets-verify",
    "status",
    "doctor",
    "next-milestone",
    "verify-milestone",
    "verification-plan",
    "error-codes",
    "quota-preflight",
    "quota-verify",
    "quota-usage",
)


class CliError(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(message)


def _add_state_arguments(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--state", default=PROJECT_STATE_FILE)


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

    paper_account = subparsers.add_parser(
        "paper-account", help="leitura read-only da conta Alpaca Paper (M2a)"
    )
    paper_account.add_argument("--config", default="config.yaml")

    order_test = subparsers.add_parser(
        "paper-order-test",
        help="plano ou teste isolado de uma ordem Paper controlada (M2b)",
    )
    order_test.add_argument("--config", default="config.yaml")
    order_test.add_argument("--db", default=None)
    order_test.add_argument("--symbol", required=True)
    order_test.add_argument("--side", choices=("buy",), required=True)
    order_test.add_argument("--qty", required=True)
    order_test.add_argument("--limit-price", required=True)
    order_test.add_argument("--approval-ref", required=True)
    order_test.add_argument("--client-order-id", required=True)
    order_test.add_argument(
        "--execute",
        action="store_true",
        help="executar somente após autorização humana explícita da ordem",
    )

    export = subparsers.add_parser("export-csv", help="exporta o ledger para CSV")
    export.add_argument("--db", required=True)
    export.add_argument("--out-dir", required=True)

    calendar = subparsers.add_parser("calendar-check", help="valida o artefato do calendário NYSE")
    calendar.add_argument("--start", default=None)
    calendar.add_argument("--end", default=None)

    schedule = subparsers.add_parser(
        "schedule-plan", help="mostra o plano da sessão sem executar nada"
    )
    schedule.add_argument("--date", required=True)
    schedule.add_argument("--now", default=None)

    datasets = subparsers.add_parser(
        "datasets-verify", help="verifica manifestos e partições Parquet"
    )
    datasets.add_argument("--root", required=True)

    status = subparsers.add_parser("status", help="estado único do projeto, sem executar nada")
    status.add_argument("--config", default="config.yaml")
    _add_state_arguments(status)
    status.add_argument("--format", choices=("json", "human"), default="json")

    doctor = subparsers.add_parser("doctor", help="diagnóstico agregado somente leitura")
    doctor.add_argument("--config", default="config.yaml")
    _add_state_arguments(doctor)
    doctor.add_argument("--format", choices=("json", "human"), default="json")

    next_milestone = subparsers.add_parser(
        "next-milestone", help="próximo milestone, bloqueios e testes"
    )
    _add_state_arguments(next_milestone)
    next_milestone.add_argument("--format", choices=("json", "human"), default="json")

    verify = subparsers.add_parser(
        "verify-milestone", help="verifica coerência do estado do projeto"
    )
    _add_state_arguments(verify)
    verify.add_argument("--root", default=None)

    plan = subparsers.add_parser(
        "verification-plan", help="markers, arquivos e comando de teste por milestone"
    )
    _add_state_arguments(plan)
    plan.add_argument("--format", choices=("json", "human"), default="json")

    catalog = subparsers.add_parser("error-codes", help="catálogo compacto de erros")
    catalog.add_argument("--code", default=None)

    quota_preflight = subparsers.add_parser(
        "quota-preflight", help="estima demanda e bloqueia preflight sem consultar rede"
    )
    quota_preflight.add_argument("--db", required=True)
    quota_preflight.add_argument("--provider", required=True)
    quota_preflight.add_argument("--endpoint", required=True)
    quota_preflight.add_argument("--month", required=True)
    quota_preflight.add_argument("--unique-symbols", required=True, type=int)
    quota_preflight.add_argument("--requests-hour", required=True, type=int)
    quota_preflight.add_argument("--requests-day", required=True, type=int)
    quota_preflight.add_argument("--bytes-estimated", required=True, type=int)

    quota_verify = subparsers.add_parser(
        "quota-verify", help="registra limites confirmados de um provedor (append-only)"
    )
    quota_verify.add_argument("--db", required=True)
    quota_verify.add_argument("--provider", required=True)
    quota_verify.add_argument("--endpoint", required=True)
    quota_verify.add_argument("--plan", required=True)
    quota_verify.add_argument("--monthly-symbol-limit", required=True, type=int)
    quota_verify.add_argument("--requests-hour-limit", required=True, type=int)
    quota_verify.add_argument("--requests-day-limit", required=True, type=int)
    quota_verify.add_argument("--bandwidth-bytes-per-month-limit", required=True, type=int)
    quota_verify.add_argument("--verified-at", required=True)
    quota_verify.add_argument("--verified-url", required=True)
    quota_verify.add_argument("--note", default=None)

    quota_usage = subparsers.add_parser(
        "quota-usage", help="relatório append-only do ledger de uso"
    )
    quota_usage.add_argument("--db", required=True)

    return parser


def _print(payload: dict[str, object], *, error: bool = False) -> None:
    stream = sys.stderr if error else sys.stdout
    stream.write(json.dumps(payload, ensure_ascii=False, sort_keys=True) + "\n")


def _resolve_db(config_path: Path, configured: str | None) -> Path:
    return resolve_db_path(load_config(config_path), configured)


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


def _cmd_paper_account(args: argparse.Namespace) -> int:
    loaded = load_config(Path(args.config))
    client = build_paper_client(loaded.config)
    report = build_readonly_report(client, loaded.config)
    _print(report)
    return 0


def _decimal_argument(value: str, name: str) -> Decimal:
    try:
        parsed = Decimal(value)
    except InvalidOperation as exc:
        raise CliError("CONTROLLED_ORDER_INVALID", f"{name} inválido") from exc
    if not parsed.is_finite():
        raise CliError("CONTROLLED_ORDER_INVALID", f"{name} inválido")
    return parsed


def _cmd_paper_order_test(args: argparse.Namespace) -> int:
    loaded = load_config(Path(args.config))
    plan = ControlledOrderPlan(
        symbol=args.symbol.upper(),
        side=args.side,
        qty=_decimal_argument(args.qty, "quantidade"),
        limit_price=_decimal_argument(args.limit_price, "limite"),
        approval_ref=args.approval_ref,
        client_order_id=args.client_order_id,
    )
    validate_controlled_order(plan)

    payload: dict[str, object] = {
        "status": "PLAN_ONLY",
        "milestone": "M2b",
        "executed": False,
        "symbol": plan.symbol,
        "side": plan.side,
        "qty": str(plan.qty),
        "limit_price": str(plan.limit_price),
        "notional_limit_usd": str(plan.qty * plan.limit_price),
        "time_in_force": "day",
        "approval_ref": plan.approval_ref,
        "client_order_id": plan.client_order_id,
        "quote_preflight": {
            "feed": loaded.config.data.paper_runtime_feed,
            "max_age_seconds": loaded.config.data.max_quote_age_seconds,
            "required_before_submit": True,
            "buy_limit_must_be_below_latest_ask": True,
            "regular_market_must_be_open": True,
        },
    }
    if not args.execute:
        _print(payload)
        return 0

    db_path = Path(args.db) if args.db is not None else _resolve_db(Path(args.config), None)
    conn = init_db(db_path)
    try:
        client = build_paper_client(loaded.config)
        data_client = build_paper_data_client(loaded.config)
        preflight = build_readonly_report(client, loaded.config)
        if int(preflight["open_orders"]["count"]) != 0:
            raise CliError(
                "CONTROLLED_ORDER_RECONCILIATION_REQUIRED",
                "ordens abertas existentes impedem o teste controlado",
            )
        if preflight["positions"]["count"] != 0:
            raise CliError(
                "CONTROLLED_ORDER_RECONCILIATION_REQUIRED",
                "posições existentes impedem o teste controlado",
            )
        clock = preflight.get("clock")
        market_open = isinstance(clock, dict) and clock.get("is_open") is True
        if not market_open:
            raise ControlledOrderError(
                "CONTROLLED_ORDER_MARKET_CLOSED",
                "ordem controlada exige sessão regular aberta",
            )

        controls = controls_from_config(loaded.config)
        submitted = submit_controlled_order(
            client,
            data_client,
            loaded.config,
            conn,
            plan,
            controls,
            market_open=market_open,
        )
        cancelled = (
            cancel_controlled_order(
                client,
                loaded.config,
                conn,
                plan,
                controls,
            )
            if submitted["status"].lower() not in {"rejected", "canceled", "cancelled", "expired"}
            else None
        )
    finally:
        conn.close()

    payload["status"] = "OK"
    payload["executed"] = True
    payload["submission"] = submitted
    payload["cancellation"] = cancelled
    _print(payload)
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


def _cmd_datasets_verify(args: argparse.Namespace) -> int:
    root = Path(args.root)
    if not root.is_dir():
        raise CliError("ROOT_NOT_FOUND", "diretório de dados inexistente")
    verified: list[dict[str, str]] = []
    for path in sorted(root.glob("*/_manifests/*.json")):
        manifest = load_manifest(path)
        if manifest.dataset != path.parent.parent.name:
            raise CliError("MANIFEST_DATASET_MISMATCH", "manifesto fora do dataset declarado")
        partition = (
            partition_dir(root, manifest.dataset, manifest.schema_version, manifest.partition_key)
            / manifest.file_name
        )
        verify_partition(
            partition,
            dataset=manifest.dataset,
            schema_version=manifest.schema_version,
            partition_key=manifest.partition_key,
            expected_content_hash=manifest.content_hash,
            expected_file_sha256=manifest.file_sha256,
        )
        verified.append({"dataset": manifest.dataset, "manifest_id": manifest.manifest_id})
    _print({"status": "OK", "manifests": len(verified), "items": verified})
    return 0


def _cmd_calendar_check(args: argparse.Namespace) -> int:
    meta = verify_calendar_artifact()
    calendar = TradingCalendar.load()
    start = date.fromisoformat(args.start) if args.start else CALENDAR_START
    end = date.fromisoformat(args.end) if args.end else CALENDAR_END
    sessions = calendar.sessions_between(start, end)
    early = [session for session in sessions if session.early_close]
    last = sessions[-1].session_date.isoformat() if sessions else None
    _print(
        {
            "status": "OK",
            "start": start.isoformat(),
            "end": end.isoformat(),
            "sessions": len(sessions),
            "early_closes": len(early),
            "last_session": last,
            "schedule_sha256": meta["files"]["nyse_schedule.csv"]["sha256"],
            "parity_role": "CONSISTENCY_NOT_INDEPENDENT",
        }
    )
    return 0


def _cmd_schedule_plan(args: argparse.Namespace) -> int:
    calendar = TradingCalendar.load()
    session_date = date.fromisoformat(args.date)
    plan = plan_session(calendar, session_date)
    steps = plan_payload(plan)
    payload: dict[str, object] = {
        "status": "OK",
        "session_date": session_date.isoformat(),
        "is_session": calendar.is_session(session_date),
        "executed": False,
        "steps": steps,
    }
    if args.now:
        now = parse_iso_utc(args.now)
        payload["now"] = now.isoformat()
        for entry, item in zip(plan, steps, strict=True):
            item["decision"] = str(entry.decide(now))
    _print(payload)
    return 0


def _emit(payload: dict[str, object], output_format: str) -> None:
    if output_format == "human":
        sys.stdout.write(render_human(payload) + "\n")
    else:
        _print(payload)


def _cmd_status(args: argparse.Namespace) -> int:
    state = load_verified_state(args.state)
    _, config = config_diagnostics(Path(args.config))
    _emit(build_status(state, config=config), args.format)
    return 0


def _cmd_doctor(args: argparse.Namespace) -> int:
    state = load_verified_state(args.state)
    payload = build_doctor(state, config_path=Path(args.config), commands=COMMAND_NAMES)
    _emit(payload, args.format)
    return 0 if payload["status"] == "OK" else 2


def _cmd_next_milestone(args: argparse.Namespace) -> int:
    state = load_verified_state(args.state)
    _emit(next_milestone_payload(state), args.format)
    return 0


def _cmd_verify_milestone(args: argparse.Namespace) -> int:
    state = load_project_state(args.state)
    root = Path(args.root) if args.root is not None else Path(args.state).resolve().parent
    problems = verify_project_state(state, root)
    if problems:
        _print(
            {
                "status": "FAIL",
                "problems": [
                    {"code": problem.code, "detail": problem.detail} for problem in problems
                ],
            },
            error=True,
        )
        return 2
    _print(
        {
            "status": "OK",
            "milestones": len(state.milestones),
            "last_completed": state.last_completed,
            "next": state.next,
        }
    )
    return 0


def _cmd_verification_plan(args: argparse.Namespace) -> int:
    state = load_verified_state(args.state)
    _emit(build_verification_plan(state), args.format)
    return 0


def _cmd_error_codes(args: argparse.Namespace) -> int:
    _print(catalog_payload(args.code))
    return 0


def _cmd_quota_preflight(args: argparse.Namespace) -> int:
    db_path = Path(args.db)
    if not db_path.is_file():
        raise CliError("DB_NOT_FOUND", "banco inexistente")
    conn = init_db(db_path)
    try:
        verified = latest_verified_limits(conn, provider_id=args.provider, endpoint=args.endpoint)
    finally:
        conn.close()
    try:
        payload = preflight_provider_usage(
            provider_id=args.provider,
            endpoint=args.endpoint,
            calendar_month=args.month,
            unique_symbols=args.unique_symbols,
            requests_hour=args.requests_hour,
            requests_day=args.requests_day,
            bytes_estimated=args.bytes_estimated,
            limits_verified=verified is not None,
            monthly_symbol_limit=verified.monthly_symbol_limit if verified else None,
            requests_hour_limit=verified.requests_hour_limit if verified else None,
            requests_day_limit=verified.requests_day_limit if verified else None,
            bandwidth_bytes_per_month_limit=(
                verified.bandwidth_bytes_per_month_limit if verified else None
            ),
        )
    except ProviderQuotaBlock as exc:
        _print({"status": "ERROR", "code": exc.code, "message": exc.message}, error=True)
        return 2
    if verified is not None:
        payload["limits_verified_at"] = verified.verified_at
        payload["limits_verified_url"] = verified.verified_url
        payload["plan"] = verified.plan
    _print(payload)
    return 0


def _cmd_quota_verify(args: argparse.Namespace) -> int:
    db_path = Path(args.db)
    if not db_path.is_file():
        raise CliError("DB_NOT_FOUND", "banco inexistente")
    conn = init_db(db_path)
    try:
        record = record_limits(
            conn,
            provider_id=args.provider,
            endpoint=args.endpoint,
            plan=args.plan,
            monthly_symbol_limit=args.monthly_symbol_limit,
            requests_hour_limit=args.requests_hour_limit,
            requests_day_limit=args.requests_day_limit,
            bandwidth_bytes_per_month_limit=args.bandwidth_bytes_per_month_limit,
            verified_at=args.verified_at,
            verified_url=args.verified_url,
            note=args.note,
        )
    finally:
        conn.close()
    _print(
        {
            "status": "OK",
            "limits_seq": record.limits_seq,
            "provider_id": record.provider_id,
            "endpoint": record.endpoint,
            "plan": record.plan,
            "record_hash": record.record_hash,
        }
    )
    return 0


def _cmd_quota_usage(args: argparse.Namespace) -> int:
    db_path = Path(args.db)
    if not db_path.is_file():
        raise CliError("DB_NOT_FOUND", "banco inexistente")
    conn = init_db(db_path)
    try:
        rows = conn.execute(
            """
            SELECT usage_seq, provider_id, endpoint, calendar_month, unique_symbols,
                   requests_hour, requests_day, bytes_observed, limit_errors,
                   limits_verified_at, limits_verified_url, plan, record_hash
            FROM provider_usage
            ORDER BY usage_seq
            """
        ).fetchall()
        limit_rows = conn.execute(
            """
            SELECT limits_seq, provider_id, endpoint, plan, monthly_symbol_limit,
                   requests_hour_limit, requests_day_limit, bandwidth_bytes_per_month_limit,
                   verified_at, verified_url, note, record_hash
            FROM provider_limits
            ORDER BY limits_seq
            """
        ).fetchall()
    finally:
        conn.close()
    _print(
        {
            "status": "OK",
            "count": len(rows),
            "usage": [dict(row) for row in rows],
            "limits_count": len(limit_rows),
            "limits": [dict(row) for row in limit_rows],
        }
    )
    return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    handlers = {
        "validate-config": _cmd_validate,
        "init-db": _cmd_init_db,
        "check-lock": _cmd_check_lock,
        "paper-account": _cmd_paper_account,
        "paper-order-test": _cmd_paper_order_test,
        "export-csv": _cmd_export_csv,
        "calendar-check": _cmd_calendar_check,
        "schedule-plan": _cmd_schedule_plan,
        "datasets-verify": _cmd_datasets_verify,
        "status": _cmd_status,
        "doctor": _cmd_doctor,
        "next-milestone": _cmd_next_milestone,
        "verify-milestone": _cmd_verify_milestone,
        "verification-plan": _cmd_verification_plan,
        "error-codes": _cmd_error_codes,
        "quota-preflight": _cmd_quota_preflight,
        "quota-verify": _cmd_quota_verify,
        "quota-usage": _cmd_quota_usage,
    }
    try:
        return handlers[args.command](args)
    except (
        BrokerError,
        ControlledOrderError,
        ConfigError,
        LedgerError,
        SchemaError,
        CsvContractError,
        InstanceLockError,
        CalendarError,
        ManifestError,
        ParquetError,
        ProviderQuotaBlock,
        ProjectStateError,
        CatalogError,
        CliError,
        QuotaLedgerError,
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
