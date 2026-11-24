from __future__ import annotations

from datetime import UTC, date, datetime

import pytest

from swingtrade.data.calendar import (
    CalendarError,
    CalendarKnowledge,
    TradingCalendar,
    calendar_metadata,
    verify_calendar_artifact,
)


@pytest.fixture(scope="module")
def calendar() -> TradingCalendar:
    return TradingCalendar.load()


def test_artifact_hashes_match_manifest() -> None:
    meta = verify_calendar_artifact()
    assert meta["counts"]["sessions"] > 4000
    assert meta["counts"]["early_closes"] > 20
    assert meta["references"][0]["role"] == "generator"
    assert meta["references"][0]["independence"] == "NOT_INDEPENDENT"
    assert calendar_metadata()["horizon"] == {"start": "2015-01-01", "end": "2030-12-31"}


@pytest.mark.parametrize(
    "closed",
    [
        date(2016, 1, 1),
        date(2026, 1, 19),
        date(2026, 2, 16),
        date(2026, 4, 3),
        date(2026, 5, 25),
        date(2026, 6, 19),
        date(2026, 9, 7),
        date(2026, 11, 26),
        date(2026, 12, 25),
        date(2018, 12, 5),
        date(2025, 1, 9),
    ],
)
def test_closed_sessions_from_artifact(calendar: TradingCalendar, closed: date) -> None:
    assert calendar.is_session(closed) is False
    with pytest.raises(CalendarError) as exc_info:
        calendar.session(closed)
    assert exc_info.value.code == "NOT_A_SESSION"


@pytest.mark.parametrize("session_date", [date(2026, 11, 27), date(2026, 12, 24)])
def test_early_close_ends_at_18_utc(calendar: TradingCalendar, session_date: date) -> None:
    session = calendar.session(session_date)
    assert session.early_close is True
    assert session.close_at.hour == 18
    assert session.close_at.minute == 0
    assert (session.close_at - session.open_at).total_seconds() == 3.5 * 3600


def test_dst_transition_uses_real_adjacent_sessions(calendar: TradingCalendar) -> None:
    before_spring = calendar.session(date(2026, 3, 6))
    after_spring = calendar.session(date(2026, 3, 9))
    assert before_spring.close_at.hour == 21
    assert after_spring.close_at.hour == 20
    assert before_spring.open_at.hour == 14 and before_spring.open_at.minute == 30
    assert after_spring.open_at.hour == 13 and after_spring.open_at.minute == 30

    before_autumn = calendar.session(date(2026, 10, 30))
    after_autumn = calendar.session(date(2026, 11, 2))
    assert before_autumn.close_at.hour == 20
    assert after_autumn.close_at.hour == 21
    assert (after_autumn.open_at - before_autumn.open_at).total_seconds() == 3 * 86400 + 3600


@pytest.mark.parametrize("sunday", [date(2026, 3, 8), date(2026, 11, 1)])
def test_dst_transition_sundays_are_not_sessions(calendar: TradingCalendar, sunday: date) -> None:
    assert calendar.is_session(sunday) is False


def test_horizon_is_fail_closed(calendar: TradingCalendar) -> None:
    for outside in (date(2014, 12, 31), date(2031, 1, 2)):
        with pytest.raises(CalendarError) as exc_info:
            calendar.is_session(outside)
        assert exc_info.value.code == "CALENDAR_HORIZON_EXCEEDED"


def test_offset_uses_official_close() -> None:
    calendar = TradingCalendar.load()
    normal = calendar.session(date(2026, 11, 25))
    early = calendar.session(date(2026, 11, 27))
    assert normal.offset_from_close(-40).hour == 20
    assert normal.offset_from_close(-40).minute == 20
    assert early.offset_from_close(-40).hour == 17 and early.offset_from_close(-40).minute == 20


def test_knowledge_never_invents_vintage() -> None:
    knowledge = CalendarKnowledge.load()
    facts = {fact.fact_id: fact for fact in knowledge.facts()}
    extraordinary = facts["CLOSED_EXTRAORDINARY:2018-12-05"]
    assert extraordinary.announced_at is None
    assert extraordinary.availability_evidence == "LIBRARY_DATA"

    before_snapshot = extraordinary.snapshot_observed_at.replace(year=2018)
    assert knowledge.as_of(before_snapshot) == ()
    with pytest.raises(CalendarError) as exc_info:
        knowledge.require_pit(extraordinary.fact_id, before_snapshot)
    assert exc_info.value.code == "CALENDAR_VINTAGE_UNAVAILABLE"

    after_snapshot = extraordinary.snapshot_observed_at
    assert knowledge.require_pit(extraordinary.fact_id, after_snapshot).fact_type == (
        "CLOSED_EXTRAORDINARY"
    )


def test_naive_knowledge_query_is_rejected() -> None:
    knowledge = CalendarKnowledge.load()
    with pytest.raises(CalendarError) as exc_info:
        knowledge.as_of(datetime(2026, 1, 1))
    assert exc_info.value.code == "NAIVE_TIMESTAMP"


def test_evidence_none_fails_closed_without_inventing_vintage() -> None:
    rows = [
        {
            "fact_id": "CLOSED_EXTRAORDINARY:2030-01-02",
            "session_date": "2030-01-02",
            "fact_type": "CLOSED_EXTRAORDINARY",
            "announced_at": "",
            "availability_evidence": "NONE",
            "snapshot_observed_at": "2026-10-24T12:00:00Z",
            "ref_url": "",
            "source_ref": "",
            "notes": "sem evidência de anúncio",
        }
    ]
    knowledge = CalendarKnowledge.from_rows(rows)
    fact = knowledge.facts()[0]

    assert fact.announced_at is None
    assert fact.available_at == fact.snapshot_observed_at
    assert [item.fact_id for item in knowledge.as_of(datetime(2026, 10, 25, tzinfo=UTC))] == [
        fact.fact_id
    ]
    with pytest.raises(CalendarError) as exc_info:
        knowledge.require_pit(fact.fact_id, datetime(2026, 12, 1, tzinfo=UTC))
    assert exc_info.value.code == "CALENDAR_VINTAGE_UNAVAILABLE"
