"""Logging estruturado em JSON Lines, com redação de segredos."""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime
from typing import Any, TextIO

from swingtrade.core.redaction import redact
from swingtrade.core.time import to_iso_utc

_LOGGER_NAME = "swingtrade"


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = getattr(record, "payload", None)
        event = getattr(record, "event", record.getMessage())
        data: dict[str, Any] = {
            "ts": to_iso_utc(datetime.fromtimestamp(record.created, tz=UTC)),
            "level": record.levelname,
            "event": event,
        }
        if isinstance(payload, dict):
            data.update(payload)
        elif payload is not None:
            data["payload"] = payload
        return json.dumps(
            redact(data),
            ensure_ascii=False,
            sort_keys=True,
            separators=(",", ":"),
            default=str,
        )


def configure_logging(level: str | int = "INFO", stream: TextIO | None = None) -> logging.Logger:
    logger = logging.getLogger(_LOGGER_NAME)
    logger.setLevel(level)
    logger.handlers.clear()
    handler = logging.StreamHandler(stream if stream is not None else sys.stdout)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    logger.propagate = False
    return logger


def get_logger(name: str | None = None) -> logging.Logger:
    return logging.getLogger(_LOGGER_NAME if name is None else f"{_LOGGER_NAME}.{name}")


def log_event(event: str, *, level: str = "INFO", **fields: Any) -> None:
    get_logger().log(
        logging.getLevelNamesMapping()[level.upper()],
        event,
        extra={"event": event, "payload": fields},
    )
