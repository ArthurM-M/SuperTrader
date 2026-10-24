from __future__ import annotations

import io
import json

import pytest

from swingtrade.core.logging import configure_logging, log_event
from swingtrade.core.redaction import REDACTED


def _records(buffer: io.StringIO) -> list[dict[str, object]]:
    return [json.loads(line) for line in buffer.getvalue().splitlines() if line]


def test_json_lines_and_key_redaction(sentinel: str) -> None:
    buffer = io.StringIO()
    configure_logging("INFO", buffer)
    log_event(
        "TEST_EVENT",
        api_key=sentinel,
        nested={"token": sentinel, "safe": "ok"},
        note=f"ALPACA_PAPER_SECRET_KEY={sentinel}",
    )
    records = _records(buffer)
    assert len(records) == 1
    record = records[0]
    assert record["event"] == "TEST_EVENT"
    assert record["level"] == "INFO"
    assert record["api_key"] == REDACTED
    assert record["nested"]["token"] == REDACTED
    assert record["nested"]["safe"] == "ok"
    assert record["note"] == REDACTED
    assert sentinel not in buffer.getvalue()


def test_timestamp_is_utc() -> None:
    buffer = io.StringIO()
    configure_logging("INFO", buffer)
    log_event("TEST_EVENT")
    timestamp = str(_records(buffer)[0]["ts"])
    assert timestamp.endswith("Z")


def test_environment_is_not_dumped(sentinel: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ALPACA_PAPER_SECRET_KEY", sentinel)
    buffer = io.StringIO()
    configure_logging("INFO", buffer)
    log_event("SAFE_EVENT", mode="paper")
    assert sentinel not in buffer.getvalue()


def test_error_level() -> None:
    buffer = io.StringIO()
    configure_logging("DEBUG", buffer)
    log_event("FAILURE", level="ERROR", code="X")
    record = _records(buffer)[0]
    assert record["level"] == "ERROR"
    assert record["code"] == "X"


def test_secret_value_is_redacted_even_under_safe_key(sentinel: str) -> None:
    buffer = io.StringIO()
    configure_logging("INFO", buffer)
    log_event("TEST_EVENT", message=f"Bearer {sentinel}")
    assert sentinel not in buffer.getvalue()
    assert _records(buffer)[0]["message"] == REDACTED
