from __future__ import annotations

import math
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

from swingtrade.data.calendar import TradingCalendar
from swingtrade.data.corporate_actions import (
    ActionType,
    CorporateAction,
    CorporateActionError,
    assert_compatible,
    dividend_per_share,
    resolve_effective_at,
    same_basis_prev_close,
    split_factor,
    total_return_r0,
)
from swingtrade.data.pit import RecordStatus

SESSION = date(2026, 1, 5)
AVAILABLE = datetime(2026, 1, 3, 12, 0, tzinfo=UTC)
INGESTED = datetime(2026, 1, 3, 12, 5, tzinfo=UTC)


def _action(action_type: ActionType, **overrides: object) -> CorporateAction:
    data: dict[str, object] = {
        "instrument_id": "ins_1",
        "action_type": action_type,
        "effective_session": SESSION,
        "available_at": AVAILABLE,
        "ingested_at": INGESTED,
        "source": "synthetic",
        "source_record_id": "r1",
    }
    data.update(overrides)
    return CorporateAction(**data)  # type: ignore[arg-type]


@pytest.fixture(scope="module")
def calendar() -> TradingCalendar:
    return TradingCalendar.load()


def test_split_and_dividend_formula_matches_spec() -> None:
    c_prev = Decimal("100")
    q_split = Decimal("2")
    same_basis = same_basis_prev_close(c_prev, q_split)
    assert same_basis == Decimal("50")

    r0 = total_return_r0(Decimal("52"), Decimal("0.25"), same_basis)
    assert r0 == pytest.approx(math.log(float(Decimal("52.25") / Decimal("50"))))


def test_split_and_dividend_can_coexist() -> None:
    split = _action(ActionType.SPLIT, ratio_num=Decimal("2"), ratio_den=Decimal("1"))
    dividend = _action(ActionType.CASH_DIVIDEND, cash_per_share=Decimal("0.25"))
    assert_compatible([split, dividend])
    actions = [split, dividend]
    assert split_factor(actions, SESSION) == Decimal("2")
    assert dividend_per_share(actions, SESSION) == Decimal("0.25")


@pytest.mark.parametrize(
    "actions",
    [
        [
            _action(ActionType.SPLIT, ratio_num=Decimal("2"), ratio_den=Decimal("1")),
            _action(ActionType.SPLIT, ratio_num=Decimal("3"), ratio_den=Decimal("1")),
        ],
        [
            _action(ActionType.CASH_DIVIDEND, cash_per_share=Decimal("0.1")),
            _action(ActionType.CASH_DIVIDEND, cash_per_share=Decimal("0.2")),
        ],
        [
            _action(ActionType.SPLIT, ratio_num=Decimal("2"), ratio_den=Decimal("1")),
            _action(ActionType.SYMBOL_CHANGE),
        ],
    ],
)
def test_incompatible_simultaneous_actions_are_rejected(
    actions: list[CorporateAction],
) -> None:
    with pytest.raises(CorporateActionError) as exc_info:
        assert_compatible(actions)
    assert exc_info.value.code == "CORPORATE_ACTION_CONFLICT"


def test_cancelled_actions_do_not_apply() -> None:
    split = _action(
        ActionType.SPLIT,
        ratio_num=Decimal("4"),
        ratio_den=Decimal("1"),
        status=RecordStatus.CANCELLED,
    )
    assert split_factor([split], SESSION) == Decimal("1")


def test_invalid_amounts_and_ratios_fail_closed() -> None:
    with pytest.raises(CorporateActionError) as exc_info:
        _action(ActionType.SPLIT).validate()
    assert exc_info.value.code == "SPLIT_RATIO_MISSING"

    with pytest.raises(CorporateActionError) as exc_info:
        _action(ActionType.SPLIT, ratio_num=Decimal("0"), ratio_den=Decimal("1")).validate()
    assert exc_info.value.code == "SPLIT_RATIO_INVALID"

    with pytest.raises(CorporateActionError) as exc_info:
        _action(ActionType.CASH_DIVIDEND, cash_per_share=Decimal("-1")).validate()
    assert exc_info.value.code == "DIVIDEND_AMOUNT_NEGATIVE"

    with pytest.raises(CorporateActionError) as exc_info:
        _action(ActionType.CASH_DIVIDEND).validate()
    assert exc_info.value.code == "DIVIDEND_AMOUNT_MISSING"


def test_effective_at_is_derived_from_official_open(calendar: TradingCalendar) -> None:
    action = _action(ActionType.SPLIT, ratio_num=Decimal("2"), ratio_den=Decimal("1"))
    derived = resolve_effective_at(action, calendar)
    assert derived == calendar.session(SESSION).open_at


def test_effective_at_outside_session_is_rejected(calendar: TradingCalendar) -> None:
    action = _action(
        ActionType.SPLIT,
        ratio_num=Decimal("2"),
        ratio_den=Decimal("1"),
        effective_at=datetime(2026, 1, 5, 3, 0, tzinfo=UTC),
    )
    with pytest.raises(CorporateActionError) as exc_info:
        resolve_effective_at(action, calendar)
    assert exc_info.value.code == "ACTION_OUTSIDE_SESSION"
