from __future__ import annotations

import json
from datetime import UTC, datetime, timedelta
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
    validate_quote_for_order,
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
    validate_controlled_order(plan)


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
        validate_controlled_order(plan)
    assert exc_info.value.code in {
        "CONTROLLED_ORDER_APPROVAL_INVALID",
        "CONTROLLED_ORDER_INVALID",
    }


def test_limit_must_be_less_than_latest_ask() -> None:
    plan = ControlledOrderPlan(
        symbol="AAPL",
        side="buy",
        qty=Decimal("0.1"),
        limit_price=Decimal("211.00"),
        approval_ref="M2B-ORDER-001",
        client_order_id="m2b-aapl-001",
    )
    quote = SimpleNamespace(
        symbol="AAPL",
        bid_price=Decimal("210.00"),
        ask_price=Decimal("211.00"),
        timestamp=datetime.now(UTC),
    )
    with pytest.raises(ControlledOrderError) as exc_info:
        validate_quote_for_order(plan, quote, max_age_seconds=5)
    assert exc_info.value.code == "CONTROLLED_ORDER_LIMIT_MARKETABLE"


@pytest.mark.parametrize(
    "quote",
    [
        None,
        SimpleNamespace(
            symbol="AAPL",
            bid_price=Decimal("210"),
            ask_price=Decimal("211"),
            timestamp=datetime.now(UTC) - timedelta(seconds=10),
        ),
        SimpleNamespace(
            symbol="AAPL",
            bid_price=Decimal("212"),
            ask_price=Decimal("211"),
            timestamp=datetime.now(UTC),
        ),
        SimpleNamespace(
            symbol="AAPL",
            bid_price=Decimal("0"),
            ask_price=Decimal("211"),
            timestamp=datetime.now(UTC),
        ),
        SimpleNamespace(
            symbol="AAPL",
            bid_price=Decimal("210"),
            ask_price=Decimal("211"),
            timestamp=datetime.now(UTC) + timedelta(seconds=30),
        ),
        SimpleNamespace(
            symbol="AAPL",
            bid_price=Decimal("210"),
            ask_price=Decimal("211"),
            timestamp=datetime.now(),
        ),
    ],
)
def test_invalid_or_stale_quote_blocks_order(quote: Any) -> None:
    plan = ControlledOrderPlan(
        symbol="AAPL",
        side="buy",
        qty=Decimal("0.1"),
        limit_price=Decimal("209.00"),
        approval_ref="M2B-ORDER-001",
        client_order_id="m2b-aapl-001",
    )
    with pytest.raises(ControlledOrderError):
        validate_quote_for_order(plan, quote, max_age_seconds=5)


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


class MockQuoteClient:
    def __init__(
        self,
        *,
        ask: Decimal = Decimal("210"),
        bid: Decimal = Decimal("209.99"),
        timestamp: datetime | None = None,
    ) -> None:
        self.ask = ask
        self.bid = bid
        self.timestamp = timestamp or datetime.now(UTC)
        self.requests: list[Any] = []

    def get_stock_latest_quote(self, request: Any) -> dict[str, Any]:
        self.requests.append(request)
        return {
            "AAPL": SimpleNamespace(
                symbol="AAPL",
                bid_price=float(self.bid),
                ask_price=float(self.ask),
                timestamp=self.timestamp,
            )
        }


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
    quote_client = MockQuoteClient()
    controls = controls_from_config(loaded.config)
    try:
        submitted = submit_controlled_order(
            client,
            quote_client,
            loaded.config,
            conn,
            plan,
            controls,
            market_open=True,
        )
        cancelled = cancel_controlled_order(
            client,
            loaded.config,
            conn,
            plan,
            controls,
        )
        quote_event = conn.execute(
            """
            SELECT payload_json FROM events
            WHERE event_type = 'M2B_ORDER_QUOTE_VALIDATED'
            """
        ).fetchone()
    finally:
        conn.close()

    assert submitted["status"] == "accepted"
    assert submitted["client_order_id"] == plan.client_order_id
    assert cancelled["status"].lower() == "canceled"
    assert client.cancelled == ["00000000-0000-0000-0000-000000000001"]
    assert len(client.submitted) == 1
    assert client.submitted[0].client_order_id == "m2b-aapl-001"
    assert quote_client.requests[0].symbol_or_symbols == "AAPL"
    assert quote_client.requests[0].feed.value == "iex"
    assert quote_event is not None
    quote_payload = json.loads(quote_event["payload_json"])
    assert quote_payload["quote_feed"] == "IEX"
    assert Decimal(quote_payload["quote_ask"]) == Decimal("210")
    assert Decimal(quote_payload["notional_limit_usd"]) == Decimal("20.900")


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
    quote_client = MockQuoteClient()
    try:
        result = submit_controlled_order(
            client,
            quote_client,
            loaded.config,
            conn,
            plan,
            controls_from_config(loaded.config),
            market_open=True,
        )
    finally:
        conn.close()

    assert result["status"] == "accepted"
    assert result["client_order_id"] == plan.client_order_id
    assert client.submitted is False
    assert quote_client.requests == []


def test_stale_quote_persists_rejection_and_never_submits(
    tmp_path: Path,
    config_path: Path,
) -> None:
    plan = ControlledOrderPlan(
        symbol="AAPL",
        side="buy",
        qty=Decimal("0.1"),
        limit_price=Decimal("209.00"),
        approval_ref="M2B-ORDER-001",
        client_order_id="m2b-aapl-004",
    )
    loaded = load_config(config_path)
    conn = init_db(tmp_path / "m2b-stale.db")
    client = MockPaperClient()
    quote_client = MockQuoteClient(timestamp=datetime.now(UTC) - timedelta(seconds=10))
    try:
        with pytest.raises(ControlledOrderError) as exc_info:
            submit_controlled_order(
                client,
                quote_client,
                loaded.config,
                conn,
                plan,
                controls_from_config(loaded.config),
                market_open=True,
            )
        row = conn.execute(
            "SELECT event_type FROM events WHERE event_type = 'M2B_ORDER_QUOTE_REJECTED'"
        ).fetchone()
    finally:
        conn.close()

    assert exc_info.value.code == "CONTROLLED_ORDER_QUOTE_STALE"
    assert client.submitted == []
    assert row is not None


class UnavailableQuoteClient:
    def get_stock_latest_quote(self, request: Any) -> None:
        raise TimeoutError("network timeout")


def test_unavailable_quote_blocks_order_and_persists_rejection(
    tmp_path: Path,
    config_path: Path,
) -> None:
    plan = ControlledOrderPlan(
        symbol="AAPL",
        side="buy",
        qty=Decimal("0.1"),
        limit_price=Decimal("209.00"),
        approval_ref="M2B-ORDER-001",
        client_order_id="m2b-aapl-005",
    )
    loaded = load_config(config_path)
    conn = init_db(tmp_path / "m2b-unavailable.db")
    client = MockPaperClient()
    try:
        with pytest.raises(ControlledOrderError) as exc_info:
            submit_controlled_order(
                client,
                UnavailableQuoteClient(),
                loaded.config,
                conn,
                plan,
                controls_from_config(loaded.config),
                market_open=True,
            )
        row = conn.execute(
            "SELECT event_type FROM events WHERE event_type = 'M2B_ORDER_QUOTE_REJECTED'"
        ).fetchone()
    finally:
        conn.close()

    assert exc_info.value.code == "CONTROLLED_ORDER_QUOTE_UNAVAILABLE"
    assert client.submitted == []
    assert row is not None


def test_closed_market_blocks_before_quote_or_submission(
    tmp_path: Path,
    config_path: Path,
) -> None:
    plan = ControlledOrderPlan(
        symbol="AAPL",
        side="buy",
        qty=Decimal("0.1"),
        limit_price=Decimal("209.00"),
        approval_ref="M2B-ORDER-001",
        client_order_id="m2b-aapl-006",
    )
    loaded = load_config(config_path)
    conn = init_db(tmp_path / "m2b-market-closed.db")
    client = MockPaperClient()
    quote_client = MockQuoteClient()
    try:
        with pytest.raises(ControlledOrderError) as exc_info:
            submit_controlled_order(
                client,
                quote_client,
                loaded.config,
                conn,
                plan,
                controls_from_config(loaded.config),
                market_open=False,
            )
    finally:
        conn.close()

    assert exc_info.value.code == "CONTROLLED_ORDER_MARKET_CLOSED"
    assert quote_client.requests == []
    assert client.submitted == []


def test_marketable_against_latest_ask_blocks_submission(
    tmp_path: Path,
    config_path: Path,
) -> None:
    plan = ControlledOrderPlan(
        symbol="AAPL",
        side="buy",
        qty=Decimal("0.1"),
        limit_price=Decimal("209.00"),
        approval_ref="M2B-ORDER-001",
        client_order_id="m2b-aapl-007",
    )
    loaded = load_config(config_path)
    conn = init_db(tmp_path / "m2b-marketable.db")
    client = MockPaperClient()
    quote_client = MockQuoteClient(ask=Decimal("208"), bid=Decimal("207"))
    try:
        with pytest.raises(ControlledOrderError) as exc_info:
            submit_controlled_order(
                client,
                quote_client,
                loaded.config,
                conn,
                plan,
                controls_from_config(loaded.config),
                market_open=True,
            )
    finally:
        conn.close()

    assert exc_info.value.code == "CONTROLLED_ORDER_LIMIT_MARKETABLE"
    assert client.submitted == []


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
    quote_client = MockQuoteClient()
    try:
        with pytest.raises(ControlledOrderError) as exc_info:
            submit_controlled_order(
                TimeoutPaperClient(),
                quote_client,
                loaded.config,
                conn,
                plan,
                controls_from_config(loaded.config),
                market_open=True,
            )
        row = conn.execute(
            "SELECT event_type FROM events WHERE event_type = 'M2B_ORDER_SUBMISSION_UNKNOWN'"
        ).fetchone()
    finally:
        conn.close()

    assert exc_info.value.code == "CONTROLLED_ORDER_SUBMISSION_UNKNOWN"
    assert row is not None
