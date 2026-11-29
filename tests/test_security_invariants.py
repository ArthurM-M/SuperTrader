from __future__ import annotations

import argparse
import ast
from pathlib import Path

import pytest

from swingtrade.cli import build_parser
from swingtrade.config import load_config
from swingtrade.config.hashing import file_sha256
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


def test_order_capable_module_is_limited_to_m2b() -> None:
    assert ORDER_CAPABLE_MODULES == frozenset(
        {"swingtrade.broker.controlled_order"}
    )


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


def test_controlled_test_requires_explicit_authorization() -> None:
    with pytest.raises(ExecutionGuardError) as exc_info:
        require_paper_execution(
            _controls(),
            "controlled_test",
            controlled_test_authorized=False,
        )
    assert exc_info.value.code == "EXECUTION_CONTROLLED_TEST_NOT_AUTHORIZED"


def test_controlled_test_allows_explicit_authorization() -> None:
    require_paper_execution(
        _controls(campaign_enabled=False, strategy_orders_enabled=False),
        "controlled_test",
        controlled_test_authorized=True,
    )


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
    from swingtrade.cli import COMMAND_NAMES
    from swingtrade.status import BLOCKED_COMMANDS

    parser = build_parser()
    subparsers = [
        action for action in parser._actions if isinstance(action, argparse._SubParsersAction)
    ]
    assert len(subparsers) == 1
    assert set(subparsers[0].choices) == set(COMMAND_NAMES)
    assert set(COMMAND_NAMES).isdisjoint(BLOCKED_COMMANDS)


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


# Bibliotecas de rede estritamente proibidas em qualquer módulo do pacote.
NETWORK_IMPORTS = {
    "http.client",
    "urllib.request",
    "requests",
    "aiohttp",
    "httpx",
}

# O SDK oficial só é permitido dentro de `swingtrade.broker` (M2a read-only).
ALPACA_IMPORTS = {"alpaca", "alpaca_py"}
BROKER_MODULE_PREFIX = "swingtrade.broker"

FORBIDDEN_ATTRIBUTES = {
    ("socket", "socket"),
    ("socket", "create_connection"),
    ("socket", "getaddrinfo"),
}


def _is_network_import(module: str) -> bool:
    return any(module == item or module.startswith(f"{item}.") for item in NETWORK_IMPORTS)


def _is_alpaca_import(module: str) -> bool:
    return any(module == item or module.startswith(f"{item}.") for item in ALPACA_IMPORTS)


def _module_for(path: Path) -> str:
    relative = path.relative_to(PROJECT_ROOT / "src")
    parts = list(relative.with_suffix("").parts)
    if parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts)


def _broker_may_use_alpaca(module: str) -> bool:
    return module == BROKER_MODULE_PREFIX or module.startswith(f"{BROKER_MODULE_PREFIX}.")


def _assert_import_allowed(name: str, module_of_file: str, path: Path) -> None:
    if _is_alpaca_import(name):
        assert _broker_may_use_alpaca(module_of_file), (
            f"{path}: import {name} fora de swingtrade.broker"
        )
        return
    assert not _is_network_import(name), f"{path}: import de rede proibido {name}"


EXPECTED_CONFIG_SHA256 = "a0fb1b2a3c7684ac6a2a14a19960c4422375ee191c18fcf8c1b2e8181bb21e99"


def test_code_does_not_open_network_outside_broker() -> None:
    for path in (PROJECT_ROOT / "src").rglob("*.py"):
        module_of_file = _module_for(path)
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    _assert_import_allowed(alias.name, module_of_file, path)
            elif isinstance(node, ast.ImportFrom) and node.module:
                _assert_import_allowed(node.module, module_of_file, path)
            elif isinstance(node, ast.Call):
                func = node.func
                if isinstance(func, ast.Attribute) and func.attr == "replace":
                    assert not (isinstance(func.value, ast.Name) and func.value.id == "os"), (
                        f"{path}: os.replace proibido (escrita não atômica com sobrescrita)"
                    )
                if isinstance(func, ast.Attribute) and func.attr in {"run", "Popen", "call"}:
                    for argument in node.args:
                        if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
                            assert "systemctl" not in argument.value
                            assert "crontab" not in argument.value
                if (
                    isinstance(func, ast.Attribute)
                    and isinstance(func.value, ast.Name)
                    and (func.value.id, func.attr) in FORBIDDEN_ATTRIBUTES
                ):
                    raise AssertionError(f"{path}: chamada de rede proibida {func.attr}")


def test_no_timer_or_service_units_are_shipped() -> None:
    units = [
        path
        for path in PROJECT_ROOT.rglob("*")
        if path.suffix in {".service", ".timer"} and ".venv" not in path.parts
    ]
    assert units == []


def test_frozen_config_hash_is_unchanged(config_path: Path) -> None:
    assert file_sha256(config_path) == EXPECTED_CONFIG_SHA256
