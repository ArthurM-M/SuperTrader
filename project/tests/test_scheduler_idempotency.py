from __future__ import annotations

import sqlite3
import subprocess
import sys
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from swingtrade.data.calendar import TradingCalendar
from swingtrade.schedule import ledger
from swingtrade.schedule.engine import BACKOFF_SECONDS, run_step
from swingtrade.schedule.steps import ScheduledStep, Step, plan_session
from swingtrade.storage.sqlite import init_db

SESSION = date(2026, 3, 9)


class FakeClock:
    def __init__(self, start: datetime) -> None:
        self.current = start
        self.sleeps: list[float] = []

    def __call__(self) -> datetime:
        return self.current

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)
        self.current += timedelta(seconds=seconds)


@pytest.fixture(scope="module")
def calendar() -> TradingCalendar:
    return TradingCalendar.load()


def _entry(calendar: TradingCalendar, step: Step) -> ScheduledStep:
    return {item.step: item for item in plan_session(calendar, SESSION)}[step]


def test_claim_is_unique_per_session_and_step(conn: sqlite3.Connection) -> None:
    assert ledger.claim(conn, session_date=SESSION, step="ORDERS") is True
    assert ledger.claim(conn, session_date=SESSION, step="ORDERS") is False
    assert ledger.is_claimed(conn, session_date=SESSION, step="ORDERS") is True


def test_terminal_state_is_unique(conn: sqlite3.Connection) -> None:
    ledger.claim(conn, session_date=SESSION, step="ORDERS")
    ledger.finish(conn, session_date=SESSION, step="ORDERS", kind=ledger.COMPLETED)
    with pytest.raises(ledger.ScheduleError) as exc_info:
        ledger.finish(conn, session_date=SESSION, step="ORDERS", kind=ledger.FAILED_FINAL)
    assert exc_info.value.code == "ALREADY_TERMINAL"


def test_attempt_outcome_is_mutually_exclusive(conn: sqlite3.Connection) -> None:
    ledger.claim(conn, session_date=SESSION, step="ORDERS")
    ledger.record_attempt_started(conn, session_date=SESSION, step="ORDERS", attempt_no=1)
    ledger.record_attempt_outcome(
        conn, session_date=SESSION, step="ORDERS", attempt_no=1, succeeded=True
    )
    with pytest.raises(ledger.ScheduleError) as exc_info:
        ledger.record_attempt_outcome(
            conn, session_date=SESSION, step="ORDERS", attempt_no=1, succeeded=False
        )
    assert exc_info.value.code == "ATTEMPT_OUTCOME_CONFLICT"


def test_three_attempts_follow_successive_backoff(
    conn: sqlite3.Connection, calendar: TradingCalendar
) -> None:
    entry = _entry(calendar, Step.ORDERS)
    clock = FakeClock(entry.anchor_utc)
    calls: list[int] = []

    def failing(attempt_no: int) -> bool:
        calls.append(attempt_no)
        return False

    outcome = run_step(
        conn, entry, now=entry.anchor_utc, handler=failing, sleeper=clock.sleep, clock=clock
    )
    assert outcome.terminal == ledger.FAILED_FINAL
    assert outcome.reason == "ATTEMPTS_EXHAUSTED"
    assert outcome.attempts == 3
    assert calls == [1, 2, 3]
    assert clock.sleeps == list(BACKOFF_SECONDS)
    assert BACKOFF_SECONDS == (60, 300)

    starts = [
        row["occurred_at_utc"]
        for row in ledger.transitions(conn, session_date=SESSION, step=str(Step.ORDERS))
        if row["kind"] == ledger.ATTEMPT_STARTED
    ]
    offsets = [
        (datetime.fromisoformat(value.replace("Z", "+00:00")) - entry.anchor_utc).total_seconds()
        for value in starts
    ]
    assert offsets == [0, 60, 360]


def test_deadline_stops_attempts_inside_window(
    conn: sqlite3.Connection, calendar: TradingCalendar
) -> None:
    entry = _entry(calendar, Step.CLOSE_RECONCILE)
    clock = FakeClock(entry.anchor_utc)
    outcome = run_step(
        conn,
        entry,
        now=entry.anchor_utc,
        handler=lambda attempt_no: False,
        sleeper=clock.sleep,
        clock=clock,
    )
    assert outcome.attempts == 2
    assert outcome.terminal == ledger.FAILED_FINAL
    assert outcome.reason == "WINDOW_EXPIRED"


def test_success_on_second_attempt(conn: sqlite3.Connection, calendar: TradingCalendar) -> None:
    entry = _entry(calendar, Step.ORDERS)
    clock = FakeClock(entry.anchor_utc)
    outcome = run_step(
        conn,
        entry,
        now=entry.anchor_utc,
        handler=lambda attempt_no: attempt_no == 2,
        sleeper=clock.sleep,
        clock=clock,
    )
    assert outcome.terminal == ledger.COMPLETED
    assert outcome.attempts == 2
    assert ledger.attempt_count(conn, session_date=SESSION, step=str(Step.ORDERS)) == 2


def test_missed_window_is_recorded_once_without_catch_up(
    conn: sqlite3.Connection, calendar: TradingCalendar
) -> None:
    entry = _entry(calendar, Step.SIGNAL_BAR)
    late = entry.deadline_utc + timedelta(minutes=5)
    called: list[int] = []

    def handler(attempt_no: int) -> bool:
        called.append(attempt_no)
        return True

    first = run_step(conn, entry, now=late, handler=handler)
    second = run_step(conn, entry, now=late + timedelta(minutes=1), handler=handler)
    assert first.terminal == ledger.MISSED_WINDOW
    assert second.terminal == ledger.MISSED_WINDOW
    assert called == []
    records = [
        row
        for row in ledger.transitions(conn, session_date=SESSION, step=str(Step.SIGNAL_BAR))
        if row["kind"] == ledger.MISSED_WINDOW
    ]
    assert len(records) == 1
    assert ledger.transitions(conn, session_date=SESSION + timedelta(days=1)) == ()


def test_restart_marks_abandoned_and_never_reexecutes(
    conn: sqlite3.Connection, calendar: TradingCalendar
) -> None:
    entry = _entry(calendar, Step.PIPELINE)
    ledger.claim(conn, session_date=SESSION, step=str(Step.PIPELINE), occurred_at=entry.anchor_utc)
    abandoned = ledger.recover_abandoned(conn, session_date=SESSION, occurred_at=entry.anchor_utc)
    assert abandoned == (str(Step.PIPELINE),)

    called: list[int] = []

    def handler(attempt_no: int) -> bool:
        called.append(attempt_no)
        return True

    outcome = run_step(conn, entry, now=entry.anchor_utc, handler=handler)
    assert outcome.reason == "ALREADY_DONE"
    assert outcome.terminal == ledger.ABANDONED
    assert called == []


def test_two_processes_only_one_claims(db_path: Path) -> None:
    init_db(db_path).close()
    code = (
        "import sys\n"
        "from datetime import date\n"
        "from swingtrade.storage.sqlite import init_db\n"
        "from swingtrade.schedule.ledger import claim\n"
        "conn = init_db(sys.argv[1])\n"
        "claimed = claim(conn, session_date=date(2026, 3, 9), step='ORDERS')\n"
        "print('CLAIMED' if claimed else 'NOOP')\n"
        "conn.close()\n"
    )
    processes = [
        subprocess.Popen(
            [sys.executable, "-c", code, str(db_path)], stdout=subprocess.PIPE, text=True
        )
        for _ in range(4)
    ]
    outputs = [process.communicate(timeout=60)[0].strip() for process in processes]
    assert outputs.count("CLAIMED") == 1
    assert outputs.count("NOOP") == 3


def test_engine_requires_sleeper_for_future_attempts(
    conn: sqlite3.Connection, calendar: TradingCalendar
) -> None:
    entry = _entry(calendar, Step.ORDERS)
    with pytest.raises(ledger.ScheduleError) as exc_info:
        run_step(conn, entry, now=entry.anchor_utc, handler=lambda n: False, max_attempts=2)
    assert exc_info.value.code == "SCHEDULER_NO_SLEEPER"


def test_not_yet_does_not_write_anything(
    conn: sqlite3.Connection, calendar: TradingCalendar
) -> None:
    entry = _entry(calendar, Step.ORDERS)
    outcome = run_step(
        conn, entry, now=entry.anchor_utc - timedelta(minutes=1), handler=lambda n: True
    )
    assert outcome.decision == "NOT_YET"
    assert outcome.executed is False
    assert ledger.transitions(conn, session_date=SESSION) == ()
    assert datetime.now(tz=UTC).tzinfo is UTC


@pytest.mark.parametrize("non_session", [date(2026, 3, 8), date(2026, 11, 1)])
def test_non_session_sunday_records_nothing(
    conn: sqlite3.Connection, calendar: TradingCalendar, non_session: date
) -> None:
    assert plan_session(calendar, non_session) == ()
    assert ledger.transitions(conn, session_date=non_session) == ()
    assert ledger.recover_abandoned(conn, session_date=non_session) == ()
    assert ledger.transitions(conn, session_date=non_session) == ()
