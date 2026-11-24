from __future__ import annotations

import sqlite3
from datetime import datetime

import pytest

from swingtrade.storage import ledger
from swingtrade.storage.ledger import (
    CampaignRecord,
    ExperimentRecord,
    LedgerError,
    append_event,
    append_experiment,
    new_event,
    register_campaign,
)

CANONICAL_COLUMNS = [
    "run_id",
    "run_type",
    "timestamp",
    "commit",
    "config_hash",
    "data_manifest_hash",
    "hypothesis_hash",
    "trial_class",
    "fidelity",
    "data_quality",
    "oos_inspected",
    "daily_returns_hash",
    "sharpe_daily",
    "n_trades",
    "notes",
]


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


def test_default_trial_class(conn: sqlite3.Connection, now: datetime) -> None:
    append_experiment(conn, _experiment(now))
    row = conn.execute("SELECT trial_class FROM experiments WHERE run_id = 'run-1'").fetchone()
    assert row["trial_class"] == "HYPOTHESIS"


def test_bugfix_requires_decision_note(conn: sqlite3.Connection, now: datetime) -> None:
    append_experiment(
        conn,
        _experiment(
            now,
            trial_class="BUGFIX",
            notes="D-026: corrigido off-by-one sem alterar regras ou limiares",
        ),
    )


@pytest.mark.parametrize(
    "notes",
    [
        None,
        "",
        "D-026",
        "D-26: ok",
        "D-026:",
        "D-026:   ",
        "D-026: ok\nsegunda linha",
    ],
)
def test_bugfix_invalid_notes(
    conn: sqlite3.Connection,
    now: datetime,
    notes: str | None,
) -> None:
    with pytest.raises(LedgerError) as exc_info:
        append_experiment(conn, _experiment(now, trial_class="BUGFIX", notes=notes))
    assert exc_info.value.code == "BUGFIX_DECISION_NOTE_INVALID"


def test_rerun_requires_prior_hash(conn: sqlite3.Connection, now: datetime) -> None:
    with pytest.raises(LedgerError) as exc_info:
        append_experiment(
            conn,
            _experiment(now, trial_class="RERUN", daily_returns_hash="daily-1"),
        )
    assert exc_info.value.code == "RERUN_WITHOUT_PRIOR_RUN"


def test_rerun_after_prior_run(conn: sqlite3.Connection, now: datetime) -> None:
    append_experiment(conn, _experiment(now, daily_returns_hash="daily-1"))
    append_experiment(
        conn,
        _experiment(now, run_id="run-2", trial_class="RERUN", daily_returns_hash="daily-1"),
    )


def test_official_requires_data_manifest(conn: sqlite3.Connection, now: datetime) -> None:
    with pytest.raises(LedgerError) as exc_info:
        append_experiment(
            conn,
            _experiment(now, run_type="official", data_quality="FORMAL"),
        )
    assert exc_info.value.code == "DATA_MANIFEST_REQUIRED"


def test_official_with_manifest_is_accepted(conn: sqlite3.Connection, now: datetime) -> None:
    append_experiment(
        conn,
        _experiment(
            now,
            run_type="official",
            data_manifest_hash="MANIFEST-1",
            data_quality="FORMAL",
            fidelity="QUOTE_TRADE",
        ),
    )


def test_experiments_columns_are_canonical(conn: sqlite3.Connection) -> None:
    columns = [row["name"] for row in conn.execute("PRAGMA table_info(experiments)")]
    assert columns == CANONICAL_COLUMNS
    assert "decision_ref" not in columns


def test_no_dsr_n_policy_is_implemented(conn: sqlite3.Connection) -> None:
    assert not hasattr(ledger, "compute_dsr_n")
    views = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='view'")}
    assert "v_dsr_trials" not in views


def test_hash_identity_dedup_is_test_only(conn: sqlite3.Connection, now: datetime) -> None:
    append_experiment(conn, _experiment(now, run_id="run-a", hypothesis_hash="same"))
    append_experiment(conn, _experiment(now, run_id="run-b", hypothesis_hash="same"))
    count = conn.execute("SELECT COUNT(DISTINCT hypothesis_hash) FROM experiments").fetchone()[0]
    assert count == 1


def test_invalid_metrics_rejected(conn: sqlite3.Connection, now: datetime) -> None:
    with pytest.raises(LedgerError) as exc_info:
        append_experiment(conn, _experiment(now, sharpe_daily=float("inf")))
    assert exc_info.value.code == "NON_FINITE_METRIC"
    with pytest.raises(LedgerError) as exc_info:
        append_experiment(conn, _experiment(now, run_id="run-neg", n_trades=-1))
    assert exc_info.value.code == "N_TRADES_INVALID"


def test_campaign_starts_disabled(conn: sqlite3.Connection, now: datetime) -> None:
    campaign = CampaignRecord(
        campaign_id="campaign-1",
        label="operational_observation",
        mode="paper",
        registered_at_utc=now,
        config_hash="cfg",
        commit_sha="abc",
    )
    register_campaign(conn, campaign)
    row = conn.execute(
        "SELECT strategy_orders_enabled FROM campaigns WHERE campaign_id = 'campaign-1'"
    ).fetchone()
    assert row["strategy_orders_enabled"] == 0
    event = conn.execute(
        "SELECT event_type FROM events WHERE campaign_id = 'campaign-1'"
    ).fetchone()
    assert event["event_type"] == "CAMPAIGN_REGISTERED_DISABLED"


def test_campaign_cannot_start_enabled(conn: sqlite3.Connection, now: datetime) -> None:
    campaign = CampaignRecord(
        campaign_id="campaign-2",
        label="teste",
        mode="paper",
        registered_at_utc=now,
        config_hash="cfg",
        commit_sha="abc",
        strategy_orders_enabled=True,
    )
    with pytest.raises(LedgerError) as exc_info:
        register_campaign(conn, campaign)
    assert exc_info.value.code == "CAMPAIGN_MUST_START_DISABLED"


def test_duplicate_campaign_rejected(conn: sqlite3.Connection, now: datetime) -> None:
    campaign = CampaignRecord(
        campaign_id="campaign-3",
        label="teste",
        mode="paper",
        registered_at_utc=now,
        config_hash="cfg",
        commit_sha="abc",
    )
    register_campaign(conn, campaign)
    with pytest.raises(LedgerError) as exc_info:
        register_campaign(conn, campaign)
    assert exc_info.value.code == "LEDGER_INTEGRITY_ERROR"


def test_invalid_event_severity(conn: sqlite3.Connection, now: datetime) -> None:
    with pytest.raises(LedgerError) as exc_info:
        append_event(conn, new_event("TEST", timestamp_utc=now, severity="DEBUG"))
    assert exc_info.value.code == "EVENT_SEVERITY_INVALID"
