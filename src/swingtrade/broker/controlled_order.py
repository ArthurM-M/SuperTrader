"""Teste isolado de uma ordem paper controlada para o M2b.

Este módulo não habilita ordens da estratégia nem campanha contínua. Toda
chamada mutante exige autorização explícita do teste controlado.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

from alpaca.common.exceptions import APIError
from alpaca.data.enums import DataFeed
from alpaca.data.requests import StockLatestQuoteRequest
from alpaca.trading.enums import OrderSide, OrderType, TimeInForce
from alpaca.trading.requests import LimitOrderRequest

from swingtrade.broker.errors import BrokerError
from swingtrade.config.models import Config
from swingtrade.core.execution import (
    ExecutionControls,
    require_paper_execution,
)
from swingtrade.core.time import utc_now
from swingtrade.storage.ledger import append_event, new_event


class ControlledOrderError(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True, slots=True)
class ControlledOrderPlan:
    symbol: str
    side: str
    qty: Decimal
    limit_price: Decimal
    approval_ref: str
    client_order_id: str


def _decimal(value: Decimal) -> bool:
    try:
        return value.is_finite() and value > 0
    except InvalidOperation:
        return False


def validate_controlled_order(
    plan: ControlledOrderPlan,
) -> None:
    if not re.fullmatch(r"[A-Z][A-Z0-9.-]{0,9}", plan.symbol):
        raise ControlledOrderError(
            "CONTROLLED_ORDER_INVALID",
            "símbolo controlado inválido",
        )
    if plan.side != "buy":
        raise ControlledOrderError(
            "CONTROLLED_ORDER_INVALID",
            "o teste controlado aceita somente compra",
        )
    if not _decimal(plan.qty) or not _decimal(plan.limit_price):
        raise ControlledOrderError(
            "CONTROLLED_ORDER_INVALID",
            "quantidade e limite devem ser positivos",
        )
    if not re.fullmatch(r"M2B-ORDER-[A-Z0-9_-]+", plan.approval_ref):
        raise ControlledOrderError(
            "CONTROLLED_ORDER_APPROVAL_INVALID",
            "aprovação M2b específica ausente",
        )
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", plan.client_order_id):
        raise ControlledOrderError(
            "CONTROLLED_ORDER_INVALID",
            "client_order_id inválido",
        )


def _quote_field(quote: Any, name: str) -> Any:
    if isinstance(quote, dict):
        return quote.get(name)
    return getattr(quote, name, None)


def validate_quote_for_order(
    plan: ControlledOrderPlan,
    quote: Any,
    *,
    max_age_seconds: int,
    checked_at: datetime | None = None,
) -> dict[str, str]:
    if quote is None:
        raise ControlledOrderError(
            "CONTROLLED_ORDER_QUOTE_MISSING",
            "cotação IEX atual ausente",
        )
    timestamp = _quote_field(quote, "timestamp")
    symbol = _quote_field(quote, "symbol")
    bid = _quote_field(quote, "bid_price")
    ask = _quote_field(quote, "ask_price")
    if (
        not isinstance(timestamp, datetime)
        or timestamp.utcoffset() is None
        or not isinstance(symbol, str)
        or symbol.upper() != plan.symbol
        or bid is None
        or ask is None
    ):
        raise ControlledOrderError(
            "CONTROLLED_ORDER_QUOTE_INVALID",
            "cotação IEX sem timestamp ou bid/ask válido",
        )
    try:
        bid_price = Decimal(str(bid))
        ask_price = Decimal(str(ask))
    except InvalidOperation:
        raise ControlledOrderError(
            "CONTROLLED_ORDER_QUOTE_INVALID",
            "preços bid/ask da cotação são inválidos",
        ) from None
    if not _decimal(bid_price) or not _decimal(ask_price) or bid_price > ask_price:
        raise ControlledOrderError(
            "CONTROLLED_ORDER_QUOTE_INVALID",
            "preços bid/ask da cotação são inválidos ou cruzados",
        )

    now = checked_at or utc_now()
    if now.utcoffset() is None:
        raise ControlledOrderError(
            "CONTROLLED_ORDER_QUOTE_INVALID",
            "horário local de validação deve incluir timezone",
        )
    age_seconds = (now.astimezone(UTC) - timestamp.astimezone(UTC)).total_seconds()
    if age_seconds < 0 or age_seconds > max_age_seconds:
        raise ControlledOrderError(
            "CONTROLLED_ORDER_QUOTE_STALE",
            "cotação ausente do intervalo de frescor permitido",
        )
    if plan.limit_price >= ask_price:
        raise ControlledOrderError(
            "CONTROLLED_ORDER_LIMIT_MARKETABLE",
            "limite de compra deve ficar abaixo do ask IEX mais recente",
        )
    return {
        "quote_feed": "IEX",
        "quote_timestamp": timestamp.astimezone(UTC).isoformat(),
        "quote_bid": str(bid_price),
        "quote_ask": str(ask_price),
        "quote_age_seconds": f"{age_seconds:.6f}",
    }


def _latest_quote(data_client: Any, config: Config, plan: ControlledOrderPlan) -> Any:
    if config.data.paper_runtime_feed.upper() != "IEX":
        raise ControlledOrderError(
            "CONTROLLED_ORDER_QUOTE_INVALID",
            "M2b exige o feed Paper IEX aprovado",
        )
    request = StockLatestQuoteRequest(
        symbol_or_symbols=plan.symbol,
        feed=DataFeed.IEX,
    )
    try:
        quotes = data_client.get_stock_latest_quote(request)
    except (APIError, TimeoutError, OSError):
        raise ControlledOrderError(
            "CONTROLLED_ORDER_QUOTE_UNAVAILABLE",
            "falha ao consultar cotação Paper IEX",
        ) from None
    if not isinstance(quotes, dict):
        raise ControlledOrderError(
            "CONTROLLED_ORDER_QUOTE_MISSING",
            "resposta da cotação Paper IEX sem o símbolo solicitado",
        )
    quote = quotes.get(plan.symbol)
    if quote is None:
        raise ControlledOrderError(
            "CONTROLLED_ORDER_QUOTE_MISSING",
            "resposta da cotação Paper IEX sem o símbolo solicitado",
        )
    return quote


def persist_controlled_order_event(
    conn: sqlite3.Connection,
    plan: ControlledOrderPlan,
    state: str,
    *,
    severity: str = "INFO",
    detail: dict[str, Any] | None = None,
) -> str:
    payload: dict[str, Any] = {
        "client_order_id": plan.client_order_id,
        "symbol": plan.symbol,
        "side": plan.side,
        "qty": str(plan.qty),
        "limit_price": str(plan.limit_price),
        "notional_limit_usd": str(plan.qty * plan.limit_price),
        "time_in_force": "day",
        "approval_ref": plan.approval_ref,
        "state": state,
    }
    if detail:
        payload.update(detail)
    return append_event(
        conn,
        new_event(
            f"M2B_ORDER_{state}",
            severity=severity,
            payload=payload,
        ),
    )


def _status(value: Any) -> str:
    status = getattr(value, "status", value)
    enum_value = getattr(status, "value", status)
    return str(enum_value) if enum_value is not None else "UNKNOWN"


def _find_order_by_client_id(client: Any, plan: ControlledOrderPlan) -> Any | None:
    try:
        return client.get_order_by_client_id(plan.client_order_id)
    except APIError as exc:
        if getattr(exc, "status_code", None) == 404:
            return None
        raise ControlledOrderError(
            "CONTROLLED_ORDER_RECONCILIATION_REQUIRED",
            "consulta por client_order_id falhou; reconciliação necessária",
        ) from None
    except (TimeoutError, OSError):
        raise ControlledOrderError(
            "CONTROLLED_ORDER_RECONCILIATION_REQUIRED",
            "consulta por client_order_id ambígua; reconciliação necessária",
        ) from None


def _order_uuid(order: Any) -> str:
    order_id = getattr(order, "id", None)
    if order_id is None or not str(order_id):
        raise ControlledOrderError(
            "CONTROLLED_ORDER_RECONCILIATION_REQUIRED",
            "corretora não retornou o UUID necessário para cancelamento",
        )
    return str(order_id)


def reconcile_controlled_order(
    client: Any,
    plan: ControlledOrderPlan,
) -> dict[str, str]:
    try:
        order = client.get_order_by_client_id(plan.client_order_id)
    except (APIError, TimeoutError, OSError):
        raise ControlledOrderError(
            "CONTROLLED_ORDER_RECONCILIATION_REQUIRED",
            "reconciliação da ordem controlada necessária",
        ) from None
    return {
        "status": _status(order),
        "client_order_id": plan.client_order_id,
    }


def submit_controlled_order(
    client: Any,
    data_client: Any,
    config: Config,
    conn: sqlite3.Connection,
    plan: ControlledOrderPlan,
    controls: ExecutionControls,
    *,
    market_open: bool,
) -> dict[str, str]:
    validate_controlled_order(plan)
    require_paper_execution(
        controls,
        "controlled_test",
        controlled_test_authorized=True,
    )
    if market_open is not True:
        raise ControlledOrderError(
            "CONTROLLED_ORDER_MARKET_CLOSED",
            "ordem controlada exige sessão regular aberta",
        )

    persist_controlled_order_event(conn, plan, "CREATED")
    existing = _find_order_by_client_id(client, plan)
    if existing is not None:
        status = _status(existing)
        persist_controlled_order_event(
            conn,
            plan,
            status.upper(),
            detail={"broker_status": status, "reconciled_before_submit": True},
        )
        return {"status": status, "client_order_id": plan.client_order_id}

    try:
        quote = _latest_quote(data_client, config, plan)
        quote_details = validate_quote_for_order(
            plan,
            quote,
            max_age_seconds=config.data.max_quote_age_seconds,
        )
    except ControlledOrderError as exc:
        persist_controlled_order_event(
            conn,
            plan,
            "QUOTE_REJECTED",
            severity="ERROR",
            detail={"error_code": exc.code},
        )
        raise
    persist_controlled_order_event(
        conn,
        plan,
        "QUOTE_VALIDATED",
        detail={"regular_market_open": True, **quote_details},
    )
    persist_controlled_order_event(conn, plan, "SUBMITTING")
    request = LimitOrderRequest(
        symbol=plan.symbol,
        qty=float(plan.qty),
        side=OrderSide.BUY,
        type=OrderType.LIMIT,
        time_in_force=TimeInForce.DAY,
        limit_price=float(plan.limit_price),
        client_order_id=plan.client_order_id,
    )
    try:
        quote_details = validate_quote_for_order(
            plan,
            quote,
            max_age_seconds=config.data.max_quote_age_seconds,
            checked_at=utc_now(),
        )
    except ControlledOrderError as exc:
        persist_controlled_order_event(
            conn,
            plan,
            "QUOTE_REJECTED",
            severity="ERROR",
            detail={"error_code": exc.code},
        )
        raise

    try:
        order = client.submit_order(request)
    except (TimeoutError, OSError):
        persist_controlled_order_event(
            conn,
            plan,
            "SUBMISSION_UNKNOWN",
            severity="ERROR",
        )
        raise ControlledOrderError(
            "CONTROLLED_ORDER_SUBMISSION_UNKNOWN",
            "timeout ou rede ambígua após submissão",
        ) from None
    except APIError as exc:
        status_code = getattr(exc, "status_code", None)
        persist_controlled_order_event(
            conn,
            plan,
            "REJECTED",
            severity="ERROR",
            detail={"http_status": status_code},
        )
        raise BrokerError(
            "ALPACA_REQUEST_FAILED",
            f"a API da Alpaca recusou a ordem (HTTP {status_code})"
            if status_code is not None
            else "a API da Alpaca recusou a ordem",
        ) from None

    status = _status(order)
    persist_controlled_order_event(
        conn,
        plan,
        status.upper(),
        detail={"broker_status": status, **quote_details},
    )
    return {
        "status": status,
        "client_order_id": plan.client_order_id,
        **quote_details,
    }


def cancel_controlled_order(
    client: Any,
    config: Config,
    conn: sqlite3.Connection,
    plan: ControlledOrderPlan,
    controls: ExecutionControls,
) -> dict[str, str]:
    require_paper_execution(
        controls,
        "controlled_test",
        controlled_test_authorized=True,
    )
    try:
        current_order = _find_order_by_client_id(client, plan)
        if current_order is None:
            raise ControlledOrderError(
                "CONTROLLED_ORDER_RECONCILIATION_REQUIRED",
                "ordem não encontrada antes do cancelamento",
            )
        current_status = _status(current_order).lower()
        if current_status in {"canceled", "cancelled", "rejected", "expired", "filled"}:
            reconciled = reconcile_controlled_order(client, plan)
            persist_controlled_order_event(
                conn,
                plan,
                reconciled["status"].upper(),
                detail=reconciled,
            )
            return reconciled
        persist_controlled_order_event(conn, plan, "CANCEL_REQUESTED")
        client.cancel_order_by_id(_order_uuid(current_order))
    except (TimeoutError, OSError):
        persist_controlled_order_event(
            conn,
            plan,
            "RECONCILIATION_ERROR",
            severity="ERROR",
        )
        raise ControlledOrderError(
            "CONTROLLED_ORDER_RECONCILIATION_REQUIRED",
            "cancelamento ambíguo; reconciliação necessária",
        ) from None
    except APIError as exc:
        status_code = getattr(exc, "status_code", None)
        persist_controlled_order_event(
            conn,
            plan,
            "RECONCILIATION_ERROR",
            severity="ERROR",
            detail={"http_status": status_code},
        )
        raise BrokerError(
            "ALPACA_REQUEST_FAILED",
            f"a API da Alpaca recusou o cancelamento (HTTP {status_code})"
            if status_code is not None
            else "a API da Alpaca recusou o cancelamento",
        ) from None

    reconciled = reconcile_controlled_order(client, plan)
    if reconciled["status"].lower() not in {"canceled", "cancelled", "rejected", "expired"}:
        persist_controlled_order_event(
            conn,
            plan,
            "RECONCILIATION_ERROR",
            severity="ERROR",
            detail=reconciled,
        )
        raise ControlledOrderError(
            "CONTROLLED_ORDER_RECONCILIATION_REQUIRED",
            "cancelamento não confirmado como terminal",
        )
    persist_controlled_order_event(conn, plan, "CANCELED", detail=reconciled)
    return reconciled
