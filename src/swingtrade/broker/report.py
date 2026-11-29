"""Relatório read-only da conta Alpaca Paper, sanitizado (M2a).

Nenhum identificador de conta, chave ou cabeçalho de autenticação é emitido.
Falhas de rede/API viram `BrokerError("ALPACA_REQUEST_FAILED")` sem encadear a
exceção do SDK, que poderia conter detalhes da requisição.
"""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from enum import Enum
from typing import Any

from alpaca.common.exceptions import APIError
from alpaca.trading.enums import QueryOrderStatus
from alpaca.trading.requests import GetOrdersRequest

from swingtrade.broker.credentials import credential_presence
from swingtrade.broker.errors import BrokerError
from swingtrade.config.models import Config
from swingtrade.core.execution import PAPER_ENDPOINT, PAPER_HOST
from swingtrade.core.time import utc_now

# Whitelist: somente campos operacionais não identificáveis.
_ACCOUNT_FIELDS: tuple[str, ...] = (
    "status",
    "currency",
    "cash",
    "portfolio_value",
    "buying_power",
    "pattern_day_trader",
    "trade_suspended_by_user",
    "trading_blocked",
    "account_blocked",
    "shorting_enabled",
    "multiplier",
)
_POSITION_FIELDS: tuple[str, ...] = ("symbol", "qty", "side", "market_value", "unrealized_pl")
_ORDER_FIELDS: tuple[str, ...] = ("symbol", "side", "type", "qty", "time_in_force", "status")
_OPEN_ORDER_LIMIT = 50
_READ_ONLY_METHODS: tuple[str, ...] = (
    "get_account",
    "get_clock",
    "get_all_positions",
    "get_orders",
)


def _jsonable(value: Any) -> Any:
    """Converte enum/datetime para JSON sem expor objetos internos."""
    if value is None or isinstance(value, (bool, int, float, str)):
        return value
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, Enum):
        return _jsonable(value.value)
    return str(value)


def _get(obj: Any, name: str) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(name)
    return getattr(obj, name, None)


def _select(obj: Any, fields: tuple[str, ...]) -> dict[str, Any]:
    return {name: _jsonable(_get(obj, name)) for name in fields}


def sanitize_account(account: Any) -> dict[str, Any]:
    return _select(account, _ACCOUNT_FIELDS)


def sanitize_positions(positions: Any) -> list[dict[str, Any]]:
    return [_select(position, _POSITION_FIELDS) for position in positions]


def sanitize_orders(orders: Any) -> list[dict[str, Any]]:
    return [_select(order, _ORDER_FIELDS) for order in orders]


def _read(fn: Any, *args: Any) -> Any:
    try:
        return fn(*args)
    except APIError as exc:
        status = getattr(exc, "status_code", None)
        detail = f" (HTTP {status})" if status is not None else ""
        raise BrokerError(
            "ALPACA_REQUEST_FAILED", f"a API da Alpaca recusou a leitura{detail}"
        ) from None
    except OSError:
        raise BrokerError("ALPACA_REQUEST_FAILED", "falha de rede ao consultar a Alpaca") from None


def build_readonly_report(
    client: Any, config: Config, *, checked_at: datetime | None = None
) -> dict[str, Any]:
    """Executa apenas leituras e devolve um payload determinístico e sanitizado."""
    orders_request = GetOrdersRequest(status=QueryOrderStatus.OPEN, limit=_OPEN_ORDER_LIMIT)
    account = _read(client.get_account)
    clock = _read(client.get_clock)
    positions = _read(client.get_all_positions)
    orders = _read(client.get_orders, orders_request)

    now = checked_at if checked_at is not None else utc_now()
    clock_ts = _get(clock, "timestamp")
    age: float | None = None
    if isinstance(clock_ts, datetime) and now.tzinfo is not None and clock_ts.tzinfo is not None:
        age = (now - clock_ts).total_seconds()

    feed = config.data.paper_runtime_feed
    return {
        "status": "OK",
        "milestone": "M2a",
        "read_only": True,
        "order_mutation": False,
        "broker": {
            "provider": config.broker.provider,
            "paper": True,
            "endpoint": PAPER_ENDPOINT,
            "host": PAPER_HOST,
        },
        "feed": {
            "feed": feed,
            "is_sip": False,
            "note": "IEX != SIP (D-015)" if feed.upper() == "IEX" else None,
        },
        "credentials": credential_presence(config.broker.credentials_env_prefix),
        "account": sanitize_account(account),
        "clock": {
            "timestamp": _jsonable(clock_ts),
            "is_open": _jsonable(_get(clock, "is_open")),
            "next_open": _jsonable(_get(clock, "next_open")),
            "next_close": _jsonable(_get(clock, "next_close")),
        },
        "clock_age_seconds": age,
        "checked_at": now.isoformat(),
        "read_only_methods": list(_READ_ONLY_METHODS),
        "positions": {"count": len(positions), "items": sanitize_positions(positions)},
        "open_orders": {
            "count": len(orders),
            "limit": _OPEN_ORDER_LIMIT,
            "items": sanitize_orders(orders),
        },
    }
