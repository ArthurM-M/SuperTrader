from __future__ import annotations

from datetime import UTC, datetime

import pytest

from swingtrade.core.time import parse_iso_utc, to_iso_utc, utc_now


def test_utc_now_is_aware() -> None:
    assert utc_now().tzinfo is not None


def test_iso_roundtrip() -> None:
    moment = datetime(2026, 10, 24, 12, 0, 0, 123456, tzinfo=UTC)
    text = to_iso_utc(moment)
    assert text.endswith("Z")
    assert parse_iso_utc(text) == moment


def test_naive_datetime_rejected() -> None:
    with pytest.raises(ValueError):
        to_iso_utc(datetime(2026, 10, 24, 12, 0))
    with pytest.raises(ValueError):
        parse_iso_utc("2026-10-24T12:00:00")
