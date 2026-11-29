from __future__ import annotations

import json
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest
from alpaca.common.exceptions import APIError
from alpaca.common.rest import BaseURL
from alpaca.trading.enums import AccountStatus, OrderSide, OrderType, TimeInForce

from swingtrade.broker import client as client_module
from swingtrade.broker.client import (
    build_paper_client,
    build_paper_data_client,
    require_paper_readonly,
)
from swingtrade.broker.credentials import (
    BrokerCredentials,
    credential_presence,
    load_credentials,
)
from swingtrade.broker.errors import BrokerError
from swingtrade.broker.report import (
    build_readonly_report,
    sanitize_account,
    sanitize_orders,
    sanitize_positions,
)
from swingtrade.cli import main
from swingtrade.config import load_config
from swingtrade.core.execution import PAPER_ENDPOINT, PAPER_HOST


def _json(text: str) -> dict[str, Any]:
    return json.loads(text.strip().splitlines()[-1])


def _fake_config(
    *,
    mode: str = "paper",
    live: bool = False,
    paper_only: bool = True,
    endpoint: str = PAPER_ENDPOINT,
    allowlist: tuple[str, ...] = (PAPER_HOST,),
) -> Any:
    return SimpleNamespace(
        app=SimpleNamespace(mode=mode, live_enabled=live),
        broker=SimpleNamespace(
            paper_only=paper_only,
            fixed_paper_endpoint=endpoint,
            trading_host_allowlist=list(allowlist),
        ),
    )


# --- credenciais -----------------------------------------------------------


def test_load_credentials_missing() -> None:
    with pytest.raises(BrokerError) as exc:
        load_credentials(environ={})
    assert exc.value.code == "ALPACA_CREDENTIALS_MISSING"


def test_load_credentials_requires_both() -> None:
    with pytest.raises(BrokerError) as exc:
        load_credentials(environ={"ALPACA_PAPER_KEY_ID": "SECRET_SENTINEL_xyz"})
    assert exc.value.code == "ALPACA_CREDENTIALS_MISSING"
    assert "SECRET_SENTINEL_xyz" not in str(exc.value)


def test_credentials_presence_never_returns_values(sentinel: str) -> None:
    environ = {"ALPACA_PAPER_KEY_ID": sentinel, "ALPACA_PAPER_SECRET_KEY": sentinel + "_S"}
    presence = credential_presence(environ=environ)
    assert presence == {
        "ALPACA_PAPER_KEY_ID": "present",
        "ALPACA_PAPER_SECRET_KEY": "present",
    }
    assert sentinel not in json.dumps(presence)


def test_credentials_absent_presence() -> None:
    assert credential_presence(environ={}) == {
        "ALPACA_PAPER_KEY_ID": "absent",
        "ALPACA_PAPER_SECRET_KEY": "absent",
    }


def test_credentials_repr_and_str_are_redacted(sentinel: str) -> None:
    creds = load_credentials(
        environ={"ALPACA_PAPER_KEY_ID": sentinel, "ALPACA_PAPER_SECRET_KEY": sentinel + "_S"}
    )
    assert sentinel not in repr(creds)
    assert sentinel not in str(creds)
    assert sentinel not in f"{creds!r}"


# --- guardrails paper ------------------------------------------------------


def test_real_config_is_valid_for_readonly(config_path) -> None:
    require_paper_readonly(load_config(config_path).config)


def test_require_paper_readonly_accepts_valid() -> None:
    require_paper_readonly(_fake_config())


@pytest.mark.parametrize(
    ("override", "code"),
    [
        ({"mode": "backtest"}, "EXECUTION_MODE_NOT_PAPER"),
        ({"live": True}, "EXECUTION_LIVE_ENABLED"),
        ({"paper_only": False}, "EXECUTION_NOT_PAPER_ONLY"),
        ({"endpoint": "https://api.alpaca.markets"}, "EXECUTION_ENDPOINT_NOT_PAPER"),
        (
            {"allowlist": (PAPER_HOST, "api.alpaca.markets")},
            "EXECUTION_HOST_ALLOWLIST_INVALID",
        ),
    ],
)
def test_require_paper_readonly_rejects(override: dict[str, Any], code: str) -> None:
    with pytest.raises(BrokerError) as exc:
        require_paper_readonly(_fake_config(**override))
    assert exc.value.code == code


def test_build_paper_client_uses_paper_true_and_no_url(config_path, monkeypatch) -> None:
    captured: dict[str, Any] = {}

    class FakeClient:
        def __init__(self, api_key, secret_key, paper=True, url_override=None):
            captured["paper"] = paper
            captured["url_override"] = url_override
            self._base_url = BaseURL.TRADING_PAPER

    monkeypatch.setattr(client_module, "TradingClient", FakeClient)
    cfg = load_config(config_path).config
    client = build_paper_client(cfg, credentials=BrokerCredentials("k", "s"))
    assert captured["paper"] is True
    assert captured["url_override"] is None
    assert client._base_url is BaseURL.TRADING_PAPER


def test_build_paper_client_rejects_non_paper_base(config_path, monkeypatch) -> None:
    class FakeClient:
        def __init__(self, *args, **kwargs):
            self._base_url = BaseURL.TRADING_LIVE

    monkeypatch.setattr(client_module, "TradingClient", FakeClient)
    cfg = load_config(config_path).config
    with pytest.raises(BrokerError) as exc:
        build_paper_client(cfg, credentials=BrokerCredentials("k", "s"))
    assert exc.value.code == "ALPACA_ENDPOINT_NOT_PAPER"


def test_build_paper_data_client_uses_fixed_data_endpoint(config_path, monkeypatch) -> None:
    captured: dict[str, Any] = {}

    class FakeDataClient:
        def __init__(self, api_key, secret_key, url_override=None):
            captured["url_override"] = url_override
            self._base_url = BaseURL.DATA

    monkeypatch.setattr(client_module, "StockHistoricalDataClient", FakeDataClient)
    cfg = load_config(config_path).config
    client = build_paper_data_client(cfg, credentials=BrokerCredentials("k", "s"))
    assert captured["url_override"] is None
    assert client._base_url is BaseURL.DATA


def test_build_paper_data_client_rejects_custom_endpoint(config_path, monkeypatch) -> None:
    class FakeDataClient:
        def __init__(self, *args, **kwargs):
            self._base_url = BaseURL.DATA_SANDBOX

    monkeypatch.setattr(client_module, "StockHistoricalDataClient", FakeDataClient)
    cfg = load_config(config_path).config
    with pytest.raises(BrokerError) as exc:
        build_paper_data_client(cfg, credentials=BrokerCredentials("k", "s"))
    assert exc.value.code == "ALPACA_DATA_ENDPOINT_INVALID"


def test_cli_paper_account_without_credentials_fails_before_network(
    config_path, monkeypatch, capsys
) -> None:
    monkeypatch.delenv("ALPACA_PAPER_KEY_ID", raising=False)
    monkeypatch.delenv("ALPACA_PAPER_SECRET_KEY", raising=False)
    assert main(["paper-account", "--config", str(config_path)]) == 2
    payload = _json(capsys.readouterr().err)
    assert payload["status"] == "ERROR"
    assert payload["code"] == "ALPACA_CREDENTIALS_MISSING"


# --- sanitização -----------------------------------------------------------


def test_sanitize_account_excludes_identifiers_and_converts_enums() -> None:
    account = {
        "id": "uuid-secret",
        "account_number": "PA000000",
        "status": AccountStatus.ACTIVE,
        "currency": "USD",
        "cash": "100000",
        "portfolio_value": "100000",
        "buying_power": "200000",
        "pattern_day_trader": False,
        "trading_blocked": False,
        "account_blocked": False,
        "shorting_enabled": True,
        "multiplier": "1",
    }
    result = sanitize_account(account)
    assert "id" not in result
    assert "account_number" not in result
    assert result["status"] == "ACTIVE"
    assert result["cash"] == "100000"
    assert result["shorting_enabled"] is True


def test_sanitize_positions_and_orders_exclude_ids() -> None:
    positions = [
        {
            "asset_id": "uuid-position",
            "symbol": "SPY",
            "qty": "1",
            "side": "long",
            "market_value": "500",
            "unrealized_pl": "5",
            "cost_basis": "495",
        }
    ]
    order = {
        "id": "uuid-order",
        "client_order_id": "coid",
        "asset_id": "uuid-asset",
        "symbol": "SPY",
        "side": OrderSide.BUY,
        "type": OrderType.LIMIT,
        "qty": "1",
        "time_in_force": TimeInForce.DAY,
    }
    position = sanitize_positions(positions)[0]
    assert "asset_id" not in position
    assert position["symbol"] == "SPY"
    sanitized_order = sanitize_orders([order])[0]
    assert "id" not in sanitized_order
    assert "client_order_id" not in sanitized_order
    assert "asset_id" not in sanitized_order
    assert sanitized_order["side"] == OrderSide.BUY.value


# --- relatório -------------------------------------------------------------


def test_build_readonly_report_sanitized_and_labeled(
    config_path, monkeypatch, sentinel: str
) -> None:
    monkeypatch.setenv("ALPACA_PAPER_KEY_ID", sentinel)
    monkeypatch.setenv("ALPACA_PAPER_SECRET_KEY", sentinel + "_S")
    cfg = load_config(config_path).config
    now = datetime(2026, 11, 29, 12, 0, tzinfo=UTC)
    clock_ts = datetime(2026, 11, 29, 11, 59, 50, tzinfo=UTC)
    account = {
        "id": "uuid",
        "account_number": "PA000000",
        "status": "ACTIVE",
        "currency": "USD",
        "cash": "100000.00",
    }

    class FakeClient:
        def get_account(self):
            return account

        def get_clock(self):
            return {
                "timestamp": clock_ts,
                "is_open": False,
                "next_open": clock_ts,
                "next_close": clock_ts,
            }

        def get_all_positions(self):
            return []

        def get_orders(self, request):
            return []

    report = build_readonly_report(FakeClient(), cfg, checked_at=now)
    assert report["status"] == "OK"
    assert report["milestone"] == "M2a"
    assert report["read_only"] is True
    assert report["order_mutation"] is False
    assert report["broker"]["endpoint"] == PAPER_ENDPOINT
    assert report["broker"]["paper"] is True
    assert report["feed"]["feed"] == "IEX"
    assert report["feed"]["is_sip"] is False
    assert report["clock_age_seconds"] == 10.0
    assert report["positions"]["count"] == 0
    assert report["open_orders"]["count"] == 0
    assert "id" not in report["account"]
    assert "account_number" not in report["account"]
    dumped = json.dumps(report)
    assert sentinel not in dumped
    assert "PA000000" not in dumped


def test_read_failure_becomes_sanitized_broker_error(config_path) -> None:
    cfg = load_config(config_path).config

    class FailingClient:
        def get_account(self):
            raise APIError("boom")

    with pytest.raises(BrokerError) as exc:
        build_readonly_report(FailingClient(), cfg)
    assert exc.value.code == "ALPACA_REQUEST_FAILED"


def test_api_error_reports_http_status_without_secrets(config_path) -> None:
    cfg = load_config(config_path).config
    http_error = SimpleNamespace(response=SimpleNamespace(status_code=401))

    class FailingClient:
        def get_account(self):
            raise APIError("boom", http_error=http_error)

    with pytest.raises(BrokerError) as exc:
        build_readonly_report(FailingClient(), cfg)
    assert exc.value.code == "ALPACA_REQUEST_FAILED"
    assert "HTTP 401" in str(exc.value)


def test_network_failure_becomes_sanitized_broker_error(config_path) -> None:
    cfg = load_config(config_path).config

    class FailingClient:
        def get_account(self):
            raise OSError("network down")

    with pytest.raises(BrokerError) as exc:
        build_readonly_report(FailingClient(), cfg)
    assert exc.value.code == "ALPACA_REQUEST_FAILED"
