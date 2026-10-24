from __future__ import annotations

from datetime import date, datetime, timedelta

import pytest

from swingtrade.data.periods import (
    DEV_END,
    DEV_START,
    LOCKBOX_END,
    LOCKBOX_START,
    OOS_END,
    OOS_START,
    WARMUP_START,
    PeriodError,
    RunType,
    check_period,
)


def _raise(code: str, run_type: RunType | str, session_date: date, **kwargs: object) -> None:
    with pytest.raises(PeriodError) as exc_info:
        check_period(run_type, session_date, **kwargs)
    assert exc_info.value.code == code


def test_normative_constants() -> None:
    assert WARMUP_START == date(2015, 1, 1)
    assert DEV_START == date(2016, 1, 1)
    assert DEV_END == date(2018, 12, 31)
    assert OOS_START == date(2019, 1, 1)
    assert OOS_END == date(2025, 6, 30)
    assert LOCKBOX_START == date(2025, 7, 1)
    assert LOCKBOX_END == date(2026, 10, 23)


@pytest.mark.parametrize("run_type", list(RunType))
def test_floor_is_inclusive_for_reading(
    run_type: RunType,
    freeze_ref: str,
) -> None:
    check_period(run_type, WARMUP_START, purpose="read", freeze_ref=freeze_ref)
    _raise(
        "READ_BEFORE_FLOOR",
        run_type,
        WARMUP_START - timedelta(days=1),
        purpose="read",
        freeze_ref=freeze_ref,
    )


def test_dev_boundaries(freeze_ref: str) -> None:
    check_period(RunType.DEV, DEV_START, purpose="evaluate", freeze_ref=freeze_ref)
    check_period(RunType.DEV, DEV_END, purpose="evaluate", freeze_ref=freeze_ref)
    _raise(
        "EVAL_BEFORE_RUN_START",
        RunType.DEV,
        DEV_START - timedelta(days=1),
        purpose="evaluate",
        freeze_ref=freeze_ref,
    )
    _raise(
        "READ_AFTER_RUN_END",
        RunType.DEV,
        DEV_END + timedelta(days=1),
        purpose="read",
        freeze_ref=freeze_ref,
    )


def test_official_reads_history_but_evaluates_only_oos(freeze_ref: str) -> None:
    check_period(RunType.OFFICIAL, DEV_END, purpose="read", freeze_ref=freeze_ref)
    _raise(
        "EVAL_BEFORE_RUN_START",
        RunType.OFFICIAL,
        DEV_END,
        purpose="evaluate",
        freeze_ref=freeze_ref,
    )
    check_period(RunType.OFFICIAL, OOS_START, purpose="evaluate", freeze_ref=freeze_ref)
    check_period(RunType.OFFICIAL, OOS_END, purpose="evaluate", freeze_ref=freeze_ref)
    _raise(
        "READ_AFTER_RUN_END",
        RunType.OFFICIAL,
        LOCKBOX_START,
        purpose="read",
        freeze_ref=freeze_ref,
    )


def test_lockbox_boundaries_and_freeze(freeze_ref: str) -> None:
    check_period(RunType.LOCKBOX, OOS_END, purpose="read", freeze_ref=freeze_ref)
    _raise(
        "EVAL_BEFORE_RUN_START",
        RunType.LOCKBOX,
        OOS_END,
        purpose="evaluate",
        freeze_ref=freeze_ref,
    )
    check_period(RunType.LOCKBOX, LOCKBOX_START, purpose="evaluate", freeze_ref=freeze_ref)
    check_period(RunType.LOCKBOX, LOCKBOX_END, purpose="evaluate", freeze_ref=freeze_ref)
    _raise(
        "READ_AFTER_RUN_END",
        RunType.LOCKBOX,
        LOCKBOX_END + timedelta(days=1),
        purpose="read",
        freeze_ref=freeze_ref,
    )


def test_lockbox_requires_freeze_even_for_reading() -> None:
    _raise(
        "LOCKBOX_NOT_AUTHORIZED",
        RunType.LOCKBOX,
        LOCKBOX_START,
        purpose="read",
    )
    _raise(
        "LOCKBOX_NOT_AUTHORIZED",
        RunType.LOCKBOX,
        LOCKBOX_START,
        purpose="evaluate",
        freeze_ref="",
    )


def test_invalid_date_and_purpose(freeze_ref: str) -> None:
    _raise(
        "INVALID_DATE",
        RunType.DEV,
        datetime(2020, 1, 1, 12, 0),  # type: ignore[arg-type]
        purpose="read",
        freeze_ref=freeze_ref,
    )
    _raise(
        "INVALID_PURPOSE",
        RunType.DEV,
        DEV_START,
        purpose="trade",
        freeze_ref=freeze_ref,
    )


def test_unknown_run_type(freeze_ref: str) -> None:
    _raise("UNKNOWN_RUN_TYPE", "paper", DEV_START, purpose="read", freeze_ref=freeze_ref)
