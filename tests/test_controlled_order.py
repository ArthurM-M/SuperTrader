from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from swingtrade.broker.controlled_order import (
    ControlledOrderError,
    ControlledOrderPlan,
    cancel_controlled_order,
    submit_controlled_order,
    validate_controlled_order,
)
from swingtrade.config import load_config
from swingtrade.core.execution import controls_from_config
from swingtrade.storage.sqlite import init_db

pytestmark = pytest.mark.m2b


def test_plan_accepts_fractional_limit_day() -> None:
    plan = ControlledOrderPlan(
        symbol="AAPL",
        side="buy",
        qty=Decimal("0.1"),
        limit_price=Decimal("1.00"),
        approval_ref="M2B-ORDER-001",
        client_order_id="m2b-aapl-001",
    )
    validate_controlled_order(plan, reference_price=Decimal("210.00"))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("side", "sell"),
        ("qty", Decimal("0")),
        ("limit_price", Decimal("0")),
        ("approval_ref", ""),
        ("client_order_id", ""),
    ],
)
def test_plan_rejects_invalid_fields(field: str, value: object) -> None:
    values = {
        "symbol": "AAPL",
        "side": "buy",
        "qty": Decimal("0.1"),
        "limit_price": Decimal("1.00"),
        "approval_ref": "M2B-ORDER-001",
        "client_order_id": "m2b-aapl-001",
    }
    values[field] = value
    plan = ControlledOrderPlan(**values)  # type: ignore[arg-type]
    with pytest.raises(ControlledOrderError) as exc_info:
        validate_controlled_order(plan, reference_price=Decimal("210.00"))
    assert exc_info.value.code in {
        "CONTROLLED_ORDER_APPROVAL_INVALID",
        "CONTROLLED_ORDER_INVALID",
    }


def test_limit_must_not_be_marketable() -> None:
    plan = ControlledOrderPlan(
        symbol="AAPL",
        side="buy",
        qty=Decimal("0.1"),
        limit_price=Decimal("211.00"),
        approval_ref="M2B-ORDER-001",
        client_order_id="m2b-aapl-001",
    )
    with pytest.raises(ControlledOrderError) as exc_info:
        validate_controlled_order(plan, reference_price=Decimal("210.00"))
    assert exc_info.value.code == "CONTROLLED_ORDER_LIMIT_NOT_SAFE"


class MockPaperClient:
    def __init__(self) -> None:
        self.submitted: list[Any] = []
        self.cancelled: list[str] = []
        self.orders_by_client_id: list[Any] = [
            None,
            SimpleNamespace(
                id="00000000-0000-0000-0000-000000000001",
                status="accepted",
            ),
            SimpleNamespace(
                id="00000000-0000-0000-0000-000000000001",
                status="canceled",
            ),
        ]

    def submit_order(self, request: object) -> SimpleNamespace:
        self.submitted.append(request)
        return SimpleNamespace(status="accepted")

    def cancel_order_by_id(self, order_id: str) -> None:
        self.cancelled.append(order_id)

    def get_order_by_client_id(self, client_order_id: str) -> Any:
        return self.orders_by_client_id.pop(0)


def test_submit_persists_intent_and_cancel_persists_terminal(
    tmp_path: Path,
    config_path: Path,
) -> None:
    plan = ControlledOrderPlan(
        symbol="AAPL",
        side="buy",
        qty=Decimal("0.1"),
        limit_price=Decimal("209.00"),
        approval_ref="M2B-ORDER-001",
        client_order_id="m2b-aapl-001",
    )
    loaded = load_config(config_path)
    conn = init_db(tmp_path / "m2b.db")
    client = MockPaperClient()
    controls = controls_from_config(loaded.config)
    try:
        submitted = submit_controlled_order(
            client,
            loaded.config,
            conn,
            plan,
            controls,
            reference_price=Decimal("210.00"),
        )
        cancelled = cancel_controlled_order(
            client,
            loaded.config,
            conn,
            plan,
            controls,
        )
    finally:
        conn.close()

    assert submitted["status"] == "accepted"
    assert submitted["client_order_id"] == plan.client_order_id
    assert cancelled["status"].lower() == "canceled"
    assert client.cancelled == ["00000000-0000-0000-0000-000000000001"]
    assert len(client.submitted) == 1
    assert client.submitted[0].client_order_id == "m2b-aapl-001"


class TimeoutPaperClient:
    def get_order_by_client_id(self, client_order_id: str) -> None:
        return None

    def submit_order(self, request: object) -> None:
        raise TimeoutError("timeout")


class ExistingOrderClient:
    def __init__(self) -> None:
        self.submitted = False

    def get_order_by_client_id(self, client_order_id: str) -> SimpleNamespace:
        return SimpleNamespace(
            id="00000000-0000-0000-0000-000000000001",
            status="accepted",
        )

    def submit_order(self, request: object) -> None:
        self.submitted = True


def test_retry_reconciles_by_client_id_without_resubmitting(
    tmp_path: Path,
    config_path: Path,
) -> None:
    plan = ControlledOrderPlan(
        symbol="AAPL",
        side="buy",
        qty=Decimal("0.1"),
        limit_price=Decimal("209.00"),
        approval_ref="M2B-ORDER-001",
        client_order_id="m2b-aapl-003",
    )
    loaded = load_config(config_path)
    conn = init_db(tmp_path / "m2b-retry.db")
    client = ExistingOrderClient()
    try:
        result = submit_controlled_order(
            client,
            loaded.config,
            conn,
            plan,
            controls_from_config(loaded.config),
            reference_price=Decimal("210.00"),
        )
    finally:
        conn.close()

    assert result["status"] == "accepted"
    assert result["client_order_id"] == plan.client_order_id
    assert client.submitted is False


def test_submit_timeout_persists_submission_unknown(
    tmp_path: Path,
    config_path: Path,
) -> None:
    plan = ControlledOrderPlan(
        symbol="AAPL",
        side="buy",
        qty=Decimal("0.1"),
        limit_price=Decimal("209.00"),
        approval_ref="M2B-ORDER-001",
        client_order_id="m2b-aapl-002",
    )
    loaded = load_config(config_path)
    conn = init_db(tmp_path / "m2b-timeout.db")
    try:
        with pytest.raises(ControlledOrderError) as exc_info:
            submit_controlled_order(
                TimeoutPaperClient(),
                loaded.config,
                conn,
                plan,
                controls_from_config(loaded.config),
                reference_price=Decimal("210.00"),
            )
        row = conn.execute(
            "SELECT event_type FROM events WHERE event_type = 'M2B_ORDER_SUBMISSION_UNKNOWN'"
        ).fetchone()
    finally:
        conn.close()

    assert exc_info.value.code == "CONTROLLED_ORDER_SUBMISSION_UNKNOWN"
    assert row is not None
