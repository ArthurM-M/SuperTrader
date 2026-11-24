from __future__ import annotations

from datetime import date
from pathlib import Path

from swingtrade.config import load_config

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_normative_values_match_documents(config_path: Path) -> None:
    config = load_config(config_path).config

    assert config.app.mode == "paper"
    assert config.app.live_enabled is False
    assert config.paper.campaign_enabled is False
    assert config.paper.strategy_orders_enabled is False
    assert config.gates.g3.active is False
    assert config.gates.g2.promotes_to_real_capital is False

    assert config.risk.initial_cash_usd == 900.0
    assert config.risk.max_weight_per_asset == 0.25
    assert config.signal.entry_s == -1.25
    assert config.signal.entry_s_floor == -3.00
    assert config.signal.exit_s == -0.50
    assert config.signal.half_life_min == 3
    assert config.signal.half_life_max == 15
    assert config.signal.adf_pvalue_max == 0.10
    assert config.signal.r2_min == 0.30
    assert config.filters.min_dollar_volume_20d == 50_000_000

    assert config.backtest.cost_base_bps_per_side == 10
    assert config.backtest.cost_stress_bps_per_side == 20
    assert config.backtest.bar_proxy.cost_base_bps_per_side == 20
    assert config.backtest.bar_proxy.cost_stress_bps_per_side == 30
    assert config.backtest.bootstrap_resamples == 10_000
    assert config.backtest.bootstrap_seed == 42
    assert config.backtest.bootstrap_block_lens == [10, 20, 40]

    placebo = config.validation.ou_placebo
    assert placebo.registered is False
    assert placebo.official_gate_enabled is False
    assert placebo.seed == 21021
    assert placebo.repetitions_per_null_scenario == 1000
    assert placebo.series_length_sessions == 252
    assert placebo.max_false_acceptance_rate == 0.05
    assert placebo.max_false_acceptances_per_scenario == 38
    assert placebo.positive_ou_half_lives_sessions == [3, 7, 15]

    assert config.backup.enabled is False
    assert config.backup.include_secrets is False
    assert config.data.quota_guard.provider_limits_verified is False
    assert config.data.quota_guard.monthly_symbol_headroom_fraction == 0.10
    assert config.paper.allow_iex_volume_as_sip_proxy is False
    assert config.paper.require_validated_liquidity_data is True


def test_periods_match_spec(config_path: Path) -> None:
    periods = load_config(config_path).config.backtest.periods
    assert periods.dev_start == date(2016, 1, 1)
    assert periods.dev_end == date(2018, 12, 31)
    assert periods.oos_start == date(2019, 1, 1)
    assert periods.oos_end == date(2025, 6, 30)
    assert periods.lockbox_start == date(2025, 7, 1)
    assert periods.lockbox_end == date(2026, 10, 23)


def test_documents_mention_same_lockbox_and_dev_rules() -> None:
    spec = (PROJECT_ROOT / "docs" / "SPEC.md").read_text(encoding="utf-8")
    validation = (PROJECT_ROOT / "docs" / "VALIDATION_SPEC.md").read_text(encoding="utf-8")
    assert "2025-07-01" in spec and "2026-10-23" in spec
    assert "2025-07-01" in validation and "2026-10-23" in validation
    assert "2015-01-01" in spec
    assert "Runs `dev` não contam" in validation


def test_config_file_keeps_frozen_weight(config_path: Path) -> None:
    raw = config_path.read_text(encoding="utf-8")
    assert "max_weight_per_asset: 0.25" in raw
    assert "live_enabled: false" in raw
    assert "campaign_enabled: false" in raw
    assert "strategy_orders_enabled: false" in raw
