"""Ledger append-only de campanhas, eventos e experiments.

Não implementa a contagem normativa de N do DSR (D-026/M4). Apenas persiste e
valida a classificação dos trials e a consistência de RERUN.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
import sqlite3
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from uuid import uuid4

from swingtrade.core.time import to_iso_utc, utc_now
from swingtrade.storage.sqlite import transaction

_TRIAL_CLASSES = frozenset({"HYPOTHESIS", "BUGFIX", "RERUN"})
_RUN_TYPES = frozenset({"dev", "official", "lockbox"})
_FIDELITIES = frozenset({"QUOTE_TRADE", "BAR_PROXY", "NONE"})
_DATA_QUALITIES = frozenset({"DEV", "EXPLORATORY", "FORMAL"})
_SEVERITIES = frozenset({"INFO", "WARN", "ERROR", "CRITICAL"})
_BUGFIX_NOTE_RE = re.compile(r"^D-\d{3}: \S(?:.*\S)?$")


class LedgerError(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True, slots=True)
class CampaignRecord:
    campaign_id: str
    label: str
    mode: str
    registered_at_utc: datetime
    config_hash: str
    commit_sha: str
    strategy_orders_enabled: bool = False
    approval_ref: str | None = None
    notes: str | None = None


@dataclass(frozen=True, slots=True)
class EventRecord:
    event_id: str
    timestamp_utc: datetime
    event_type: str
    severity: str = "INFO"
    run_id: str | None = None
    campaign_id: str | None = None
    payload: Mapping[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ExperimentRecord:
    run_id: str
    run_type: str
    timestamp: datetime
    commit: str
    config_hash: str
    data_manifest_hash: str
    hypothesis_hash: str
    trial_class: str = "HYPOTHESIS"
    fidelity: str = "NONE"
    data_quality: str = "DEV"
    oos_inspected: bool = False
    daily_returns_hash: str | None = None
    sharpe_daily: float | None = None
    n_trades: int | None = None
    notes: str | None = None


def _canonical_json(payload: Mapping[str, Any]) -> str:
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
        default=str,
    )


def _wrap_integrity(exc: sqlite3.IntegrityError) -> LedgerError:
    return LedgerError("LEDGER_INTEGRITY_ERROR", "violação de constraint do ledger")


def _insert_event(conn: sqlite3.Connection, event: EventRecord) -> str:
    if event.severity not in _SEVERITIES:
        raise LedgerError("EVENT_SEVERITY_INVALID", "severidade de evento inválida")
    if not event.event_type:
        raise LedgerError("EVENT_TYPE_INVALID", "event_type vazio")

    payload_json = _canonical_json(event.payload)
    record_hash = hashlib.sha256(payload_json.encode("utf-8")).hexdigest()
    conn.execute(
        """
        INSERT INTO events (
            event_id, timestamp_utc, event_type, severity, run_id,
            campaign_id, payload_json, record_hash
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            event.event_id,
            to_iso_utc(event.timestamp_utc),
            event.event_type,
            event.severity,
            event.run_id,
            event.campaign_id,
            payload_json,
            record_hash,
        ),
    )
    return record_hash


def append_event(conn: sqlite3.Connection, event: EventRecord) -> str:
    try:
        with transaction(conn):
            return _insert_event(conn, event)
    except sqlite3.IntegrityError as exc:
        raise _wrap_integrity(exc) from exc


def new_event(
    event_type: str,
    *,
    timestamp_utc: datetime | None = None,
    severity: str = "INFO",
    run_id: str | None = None,
    campaign_id: str | None = None,
    payload: Mapping[str, Any] | None = None,
) -> EventRecord:
    return EventRecord(
        event_id=str(uuid4()),
        timestamp_utc=timestamp_utc or utc_now(),
        event_type=event_type,
        severity=severity,
        run_id=run_id,
        campaign_id=campaign_id,
        payload=payload or {},
    )


def register_campaign(conn: sqlite3.Connection, campaign: CampaignRecord) -> None:
    if campaign.mode != "paper":
        raise LedgerError("CAMPAIGN_MODE_INVALID", "campanha deve ser paper")
    if campaign.strategy_orders_enabled is not False:
        raise LedgerError("CAMPAIGN_MUST_START_DISABLED", "campanha começa desabilitada")

    try:
        with transaction(conn):
            conn.execute(
                """
                INSERT INTO campaigns (
                    campaign_id, label, mode, registered_at_utc, config_hash,
                    commit_sha, strategy_orders_enabled, approval_ref, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    campaign.campaign_id,
                    campaign.label,
                    campaign.mode,
                    to_iso_utc(campaign.registered_at_utc),
                    campaign.config_hash,
                    campaign.commit_sha,
                    0,
                    campaign.approval_ref,
                    campaign.notes,
                ),
            )
            _insert_event(
                conn,
                EventRecord(
                    event_id=str(uuid4()),
                    timestamp_utc=campaign.registered_at_utc,
                    event_type="CAMPAIGN_REGISTERED_DISABLED",
                    severity="INFO",
                    campaign_id=campaign.campaign_id,
                    payload={
                        "campaign_id": campaign.campaign_id,
                        "label": campaign.label,
                        "strategy_orders_enabled": False,
                        "config_hash": campaign.config_hash,
                    },
                ),
            )
    except sqlite3.IntegrityError as exc:
        raise _wrap_integrity(exc) from exc


def record_db_initialized(
    conn: sqlite3.Connection,
    *,
    app_version: str,
    timestamp_utc: datetime | None = None,
) -> None:
    append_event(
        conn,
        new_event(
            "DB_INITIALIZED",
            timestamp_utc=timestamp_utc,
            payload={"app_version": app_version},
        ),
    )


def append_experiment(conn: sqlite3.Connection, experiment: ExperimentRecord) -> None:
    if experiment.run_type not in _RUN_TYPES:
        raise LedgerError("RUN_TYPE_INVALID", "run_type inválido")
    if experiment.trial_class not in _TRIAL_CLASSES:
        raise LedgerError("TRIAL_CLASS_INVALID", "trial_class inválido")
    if experiment.fidelity not in _FIDELITIES:
        raise LedgerError("FIDELITY_INVALID", "fidelity inválida")
    if experiment.data_quality not in _DATA_QUALITIES:
        raise LedgerError("DATA_QUALITY_INVALID", "data_quality inválida")
    if experiment.oos_inspected not in (True, False):
        raise LedgerError("OOS_INSPECTED_INVALID", "oos_inspected deve ser booleano")
    if experiment.n_trades is not None and experiment.n_trades < 0:
        raise LedgerError("N_TRADES_INVALID", "n_trades não pode ser negativo")
    if experiment.sharpe_daily is not None and not math.isfinite(experiment.sharpe_daily):
        raise LedgerError("NON_FINITE_METRIC", "sharpe_daily deve ser finito")

    if experiment.run_type != "dev" and experiment.data_manifest_hash == "NONE":
        raise LedgerError(
            "DATA_MANIFEST_REQUIRED",
            "run oficial/lockbox exige manifesto de dados",
        )

    if experiment.trial_class == "BUGFIX" and (
        experiment.notes is None or _BUGFIX_NOTE_RE.fullmatch(experiment.notes) is None
    ):
        raise LedgerError(
            "BUGFIX_DECISION_NOTE_INVALID",
            "BUGFIX exige notes no formato 'D-###: motivo'",
        )

    if experiment.trial_class == "RERUN":
        if experiment.daily_returns_hash is None:
            raise LedgerError("RERUN_WITHOUT_PRIOR_RUN", "RERUN exige daily_returns_hash")
        prior = conn.execute(
            "SELECT 1 FROM experiments WHERE daily_returns_hash = ? LIMIT 1",
            (experiment.daily_returns_hash,),
        ).fetchone()
        if prior is None:
            raise LedgerError(
                "RERUN_WITHOUT_PRIOR_RUN",
                "RERUN sem run anterior correspondente",
            )

    try:
        with transaction(conn):
            conn.execute(
                """
                INSERT INTO experiments (
                    run_id, run_type, timestamp, "commit", config_hash,
                    data_manifest_hash, hypothesis_hash, trial_class, fidelity,
                    data_quality, oos_inspected, daily_returns_hash, sharpe_daily,
                    n_trades, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    experiment.run_id,
                    experiment.run_type,
                    to_iso_utc(experiment.timestamp),
                    experiment.commit,
                    experiment.config_hash,
                    experiment.data_manifest_hash,
                    experiment.hypothesis_hash,
                    experiment.trial_class,
                    experiment.fidelity,
                    experiment.data_quality,
                    int(experiment.oos_inspected),
                    experiment.daily_returns_hash,
                    experiment.sharpe_daily,
                    experiment.n_trades,
                    experiment.notes,
                ),
            )
    except sqlite3.IntegrityError as exc:
        raise _wrap_integrity(exc) from exc


def list_experiments(conn: sqlite3.Connection) -> list[sqlite3.Row]:
    return conn.execute("SELECT * FROM experiments ORDER BY run_id").fetchall()
