from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest

from swingtrade.data.calendar import EXCHANGE_TZ, TradingCalendar
from swingtrade.schedule.steps import (
    Step,
    StepDecision,
    next_wakeup,
    plan_payload,
    plan_session,
)

SESSION = date(2026, 3, 9)


@pytest.fixture(scope="module")
def calendar() -> TradingCalendar:
    return TradingCalendar.load()


def test_plan_has_all_steps_in_normative_order(calendar: TradingCalendar) -> None:
    plan = plan_session(calendar, SESSION)
    assert [entry.step for entry in plan] == list(Step)
    close = calendar.official_close(SESSION)
    by_step = {entry.step: entry for entry in plan}
    assert by_step[Step.SIGNAL_BAR].anchor_utc == close - timedelta(minutes=40)
    assert by_step[Step.PIPELINE].anchor_utc == close - timedelta(minutes=22)
    assert by_step[Step.ORDERS].anchor_utc == close - timedelta(minutes=15)
    assert by_step[Step.EMERGENCY_EXIT].anchor_utc == close - timedelta(minutes=2)
    assert by_step[Step.CLOSE_RECONCILE].anchor_utc == close + timedelta(minutes=5)
    assert by_step[Step.POSTCLOSE_RECONCILE].anchor_utc == close + timedelta(minutes=10)
    assert by_step[Step.DAILY_REPORT].anchor_utc == close + timedelta(minutes=15)
    assert by_step[Step.DAILY_REPORT].deadline_utc == close + timedelta(minutes=45)


def test_report_window_is_close_plus_15_to_close_plus_45(calendar: TradingCalendar) -> None:
    plan = {entry.step: entry for entry in plan_session(calendar, SESSION)}
    report = plan[Step.DAILY_REPORT]
    assert (report.deadline_utc - report.anchor_utc) == timedelta(minutes=30)
    assert report.decide(report.anchor_utc) is StepDecision.EXECUTE
    assert report.decide(report.deadline_utc) is StepDecision.MISSED_WINDOW


def test_ingest_deadline_uses_configured_seconds(calendar: TradingCalendar) -> None:
    plan = {entry.step: entry for entry in plan_session(calendar, SESSION)}
    ingest = plan[Step.PREOPEN_INGEST]
    assert (ingest.deadline_utc - ingest.anchor_utc) == timedelta(seconds=600)


def test_early_close_shifts_close_relative_anchors(calendar: TradingCalendar) -> None:
    early = date(2026, 11, 27)
    plan = {entry.step: entry for entry in plan_session(calendar, early)}
    assert plan[Step.ORDERS].anchor_utc.hour == 17
    assert plan[Step.ORDERS].anchor_utc.minute == 45
    # VIX não pode ultrapassar o fechamento oficial em early close
    assert plan[Step.VIX_SNAPSHOT].deadline_utc == calendar.official_close(early)


@pytest.mark.parametrize(
    "non_session",
    [date(2026, 11, 26), date(2026, 11, 28), date(2026, 3, 8), date(2026, 11, 1)],
)
def test_no_plan_without_session(calendar: TradingCalendar, non_session: date) -> None:
    assert plan_session(calendar, non_session) == ()


def test_dst_shifts_utc_but_not_local_anchor(calendar: TradingCalendar) -> None:
    before = {entry.step: entry for entry in plan_session(calendar, date(2026, 3, 6))}
    after = {entry.step: entry for entry in plan_session(calendar, date(2026, 3, 9))}
    assert before[Step.SIGNAL_BAR].anchor_utc.hour == 20
    assert after[Step.SIGNAL_BAR].anchor_utc.hour == 19
    for plan in (before, after):
        local = plan[Step.SIGNAL_BAR].anchor_utc.astimezone(EXCHANGE_TZ)
        assert local.strftime("%H:%M") == "15:20"


def test_decision_boundaries(calendar: TradingCalendar) -> None:
    entry = {item.step: item for item in plan_session(calendar, SESSION)}[Step.ORDERS]
    assert entry.decide(entry.anchor_utc - timedelta(seconds=1)) is StepDecision.NOT_YET
    assert entry.decide(entry.anchor_utc) is StepDecision.EXECUTE
    assert entry.decide(entry.deadline_utc - timedelta(seconds=1)) is StepDecision.EXECUTE
    assert entry.decide(entry.deadline_utc) is StepDecision.MISSED_WINDOW


def test_next_wakeup_is_pure_and_ordered(calendar: TradingCalendar) -> None:
    plan = plan_session(calendar, SESSION)
    start = plan[0].anchor_utc - timedelta(hours=1)
    wake = next_wakeup(plan, start)
    assert wake == plan[0].anchor_utc
    assert next_wakeup(plan, plan[-1].anchor_utc) is None
    payload = plan_payload(plan)
    assert payload[0]["step"] == str(Step.PREOPEN_INGEST)
    assert payload[0]["anchor_et"].endswith("-05:00") or payload[0]["anchor_et"].endswith("-04:00")


def test_scheduled_step_rejects_naive_clock(calendar: TradingCalendar) -> None:
    entry = plan_session(calendar, SESSION)[0]
    with pytest.raises(ValueError):
        entry.decide(datetime(2026, 3, 9, 12, 0))
    assert entry.anchor_utc.tzinfo == UTC
