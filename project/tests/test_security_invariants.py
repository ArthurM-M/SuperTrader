from __future__ import annotations

import argparse
import ast
from pathlib import Path

import pytest

from swingtrade.cli import build_parser
from swingtrade.config import load_config
from swingtrade.core.execution import (
    ORDER_CAPABLE_MODULES,
    PAPER_ENDPOINT,
    PAPER_HOST,
    ExecutionControls,
    ExecutionGuardError,
    controls_from_config,
    require_paper_execution,
)
from tests._security_ast import scan_source, scan_tree

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _controls(**overrides: object) -> ExecutionControls:
    values: dict[str, object] = {
        "mode": "paper",
        "live_enabled": False,
        "paper_only": True,
        "endpoint": PAPER_ENDPOINT,
        "host_allowlist": (PAPER_HOST,),
        "campaign_enabled": True,
        "strategy_orders_enabled": True,
    }
    values.update(overrides)
    return ExecutionControls(**values)  # type: ignore[arg-type]


def test_real_source_has_no_security_violations() -> None:
    assert scan_tree(PROJECT_ROOT / "src") == []


def test_order_capable_modules_empty_in_m0() -> None:
    assert ORDER_CAPABLE_MODULES == frozenset()


def test_guard_allows_complete_controls() -> None:
    require_paper_execution(_controls(), "strategy")


@pytest.mark.parametrize(
    ("override", "code"),
    [
        ({"mode": "backtest"}, "EXECUTION_MODE_NOT_PAPER"),
        ({"live_enabled": True}, "EXECUTION_LIVE_ENABLED"),
        ({"paper_only": False}, "EXECUTION_NOT_PAPER_ONLY"),
        (
            {"host_allowlist": (PAPER_HOST, "api.alpaca.markets")},
            "EXECUTION_HOST_ALLOWLIST_INVALID",
        ),
        ({"campaign_enabled": False}, "EXECUTION_CAMPAIGN_DISABLED"),
        ({"strategy_orders_enabled": False}, "EXECUTION_STRATEGY_ORDERS_DISABLED"),
    ],
)
def test_guard_rejects_missing_controls(override: dict[str, object], code: str) -> None:
    with pytest.raises(ExecutionGuardError) as exc_info:
        require_paper_execution(_controls(**override), "strategy")
    assert exc_info.value.code == code


@pytest.mark.parametrize(
    "endpoint",
    [
        "https://api.alpaca.markets",
        "http://paper-api.alpaca.markets",
        "https://paper-api.alpaca.markets.evil.com",
        "https://paper-api.alpaca.markets@evil.com",
        "https://paper-api.alpaca.markets:8443",
        "https://paper-api.alpaca.markets/v2",
        "not-a-url",
    ],
)
def test_guard_rejects_non_paper_endpoints(endpoint: str) -> None:
    with pytest.raises(ExecutionGuardError) as exc_info:
        require_paper_execution(_controls(endpoint=endpoint), "strategy")
    assert exc_info.value.code == "EXECUTION_ENDPOINT_NOT_PAPER"


def test_controlled_test_stays_blocked() -> None:
    with pytest.raises(ExecutionGuardError) as exc_info:
        require_paper_execution(_controls(), "controlled_test")
    assert exc_info.value.code == "EXECUTION_CONTROLLED_TEST_NOT_AUTHORIZED"


def test_invalid_intent() -> None:
    with pytest.raises(ExecutionGuardError) as exc_info:
        require_paper_execution(_controls(), "buy")
    assert exc_info.value.code == "EXECUTION_INTENT_INVALID"


def test_config_builds_disabled_controls(config_path: Path) -> None:
    controls = controls_from_config(load_config(config_path).config)
    with pytest.raises(ExecutionGuardError) as exc_info:
        require_paper_execution(controls, "strategy")
    assert exc_info.value.code == "EXECUTION_CAMPAIGN_DISABLED"


def _codes(source: str, module: str, authorized: frozenset[str] = frozenset()) -> set[str]:
    return {violation.code for violation in scan_source(source, module, authorized)}


def test_ast_detects_direct_sdk_call_outside_authorized_module() -> None:
    source = "def f(client):\n    client.submit_order(req)\n"
    codes = _codes(source, "bad.module")
    assert "ORDER_METHOD_OUTSIDE_AUTHORIZED_MODULE" in codes
    assert "ORDER_METHOD_WITHOUT_GUARD" in codes


def test_ast_detects_missing_guard_in_authorized_module() -> None:
    source = "def f(client):\n    client.submit_order(req)\n"
    codes = _codes(source, "good.module", frozenset({"good.module"}))
    assert codes == {"ORDER_METHOD_WITHOUT_GUARD"}


def test_ast_accepts_guarded_order_in_authorized_module() -> None:
    source = (
        "def f(client, controls):\n"
        "    require_paper_execution(controls, 'strategy')\n"
        "    return client.submit_order(req)\n"
    )
    assert _codes(source, "good.module", frozenset({"good.module"})) == set()


def test_ast_detects_alias() -> None:
    source = "def f(client):\n    submit = client.submit_order\n    return submit(req)\n"
    assert "ORDER_METHOD_ALIASED" in _codes(source, "bad.module")


def test_ast_detects_getattr_call() -> None:
    source = "def f(client):\n    getattr(client, 'submit_order')(req)\n"
    assert "ORDER_METHOD_OUTSIDE_AUTHORIZED_MODULE" in _codes(source, "bad.module")


def test_ast_allows_read_only_orders_call() -> None:
    source = "def f(client):\n    return client.get_orders()\n"
    assert _codes(source, "bad.module") == set()


def test_ast_requires_paper_true_and_fixed_url() -> None:
    assert _codes("client = TradingClient('k', 's', paper=True)\n", "m") == set()
    assert "TRADING_CLIENT_PAPER_REQUIRED" in _codes(
        "client = TradingClient('k', 's')\n",
        "m",
    )
    codes = _codes(
        "client = TradingClient('k', 's', paper=True, url_override='https://api.alpaca.markets')\n",
        "m",
    )
    assert "TRADING_CLIENT_CUSTOM_URL" in codes
    assert "LIVE_OR_UNAUTHORIZED_HOST" in codes
    assert (
        _codes(
            "client = TradingClient('k', 's', paper=True, "
            "url_override='https://paper-api.alpaca.markets')\n",
            "m",
        )
        == set()
    )


def test_ast_blocks_live_hosts_and_order_endpoint() -> None:
    assert "LIVE_OR_UNAUTHORIZED_HOST" in _codes("URL = 'https://api.alpaca.markets'\n", "m")
    assert _codes("URL = 'https://paper-api.alpaca.markets'\n", "m") == set()
    assert "ORDER_ENDPOINT_OUTSIDE_AUTHORIZED_MODULE" in _codes("PATH = '/v2/orders'\n", "m")
    assert _codes("PATH = '/v2/orders'\n", "good.module", frozenset({"good.module"})) == set()


def test_cli_has_no_order_commands() -> None:
    parser = build_parser()
    subparsers = [
        action for action in parser._actions if isinstance(action, argparse._SubParsersAction)
    ]
    assert len(subparsers) == 1
    assert set(subparsers[0].choices) == {
        "validate-config",
        "init-db",
        "check-lock",
        "export-csv",
    }


def test_no_live_adapter_classes() -> None:
    for path in (PROJECT_ROOT / "src").rglob("*.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.ClassDef):
                assert "live" not in node.name.lower()


def test_config_endpoint_is_fixed_paper(config_path: Path) -> None:
    config = load_config(config_path).config
    assert config.broker.fixed_paper_endpoint == PAPER_ENDPOINT
    assert config.broker.trading_host_allowlist == [PAPER_HOST]
