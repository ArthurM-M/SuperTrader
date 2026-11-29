"""Teste isolado de uma ordem paper controlada para o M2b.

Este módulo não habilita ordens da estratégia nem campanha contínua. Toda
chamada mutante exige autorização explícita do teste controlado.
"""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any

from alpaca.common.exceptions import APIError
from alpaca.trading.enums import OrderSide, OrderType, TimeInForce
from alpaca.trading.requests import LimitOrderRequest

from swingtrade.broker.errors import BrokerError
from swingtrade.config.models import Config
from swingtrade.core.execution import (
    ExecutionControls,
    require_paper_execution,
)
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
    *,
    reference_price: Decimal,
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
    if not _decimal(reference_price):
        raise ControlledOrderError(
            "CONTROLLED_ORDER_LIMIT_NOT_SAFE",
            "preço de referência inválido",
        )
    if plan.limit_price >= reference_price:
        raise ControlledOrderError(
            "CONTROLLED_ORDER_LIMIT_NOT_SAFE",
            "limite não pode ser marketable em relação ao preço de referência",
        )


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
    config: Config,
    conn: sqlite3.Connection,
    plan: ControlledOrderPlan,
    controls: ExecutionControls,
    *,
    reference_price: Decimal,
) -> dict[str, str]:
    validate_controlled_order(plan, reference_price=reference_price)
    require_paper_execution(
        controls,
        "controlled_test",
        controlled_test_authorized=True,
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
        detail={"broker_status": status},
    )
    return {"status": status, "client_order_id": plan.client_order_id}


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
