"""Consistência estrutural entre configuração, fontes de verdade e documentos.

A igualdade dos valores numéricos com o pacote aprovado já é garantida por
`test_security_invariants.py::test_frozen_config_hash_is_unchanged` (SHA-256 de
`config.yaml`). Este arquivo não repete literais numéricos: verifica apenas
estrutura, guardrails e a ligação com a fonte única de períodos/documentos.
"""

from __future__ import annotations

from pathlib import Path

from swingtrade.config import load_config
from swingtrade.data.periods import (
    DEV_END,
    DEV_START,
    LOCKBOX_END,
    LOCKBOX_START,
    OOS_END,
    OOS_START,
    WARMUP_START,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_structural_flags_are_safe(config_path: Path) -> None:
    config = load_config(config_path).config
    assert config.app.mode == "paper"
    assert config.app.live_enabled is False
    assert config.paper.campaign_enabled is False
    assert config.paper.strategy_orders_enabled is False
    assert config.gates.g3.active is False
    assert config.gates.g2.promotes_to_real_capital is False
    assert config.backup.include_secrets is False
    assert config.paper.allow_iex_volume_as_sip_proxy is False


def test_periods_follow_the_single_source(config_path: Path) -> None:
    periods = load_config(config_path).config.backtest.periods
    configured = (
        periods.dev_start,
        periods.dev_end,
        periods.oos_start,
        periods.oos_end,
        periods.lockbox_start,
        periods.lockbox_end,
    )
    assert configured == (DEV_START, DEV_END, OOS_START, OOS_END, LOCKBOX_START, LOCKBOX_END)


def test_data_dates_follow_period_source(config_path: Path) -> None:
    data = load_config(config_path).config.data
    assert data.warmup_start_date == WARMUP_START
    assert data.start_date == DEV_START


def test_documents_share_lockbox_and_dev_rules() -> None:
    spec = (PROJECT_ROOT / "docs" / "SPEC.md").read_text(encoding="utf-8")
    validation = (PROJECT_ROOT / "docs" / "VALIDATION_SPEC.md").read_text(encoding="utf-8")
    assert LOCKBOX_START.isoformat() in spec
    assert LOCKBOX_END.isoformat() in spec
    assert LOCKBOX_START.isoformat() in validation
    assert LOCKBOX_END.isoformat() in validation
    assert WARMUP_START.isoformat() in spec
    assert "Runs `dev` não contam" in validation
