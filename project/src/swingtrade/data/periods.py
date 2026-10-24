"""Trava de períodos e lockbox (SPEC §1.7 / VALIDATION_SPEC §1).

Há duas janelas distintas:

- leitura: do piso de aquecimento até o fim do run;
- avaliação: do início ao fim do período de avaliação do run.

O limite inferior de leitura é o piso de aquecimento, não o início da avaliação;
sem isso, features de 2019 e do lockbox não poderiam ser calculadas com dados
anteriores. O limite superior é sempre o fim do run.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum


class RunType(StrEnum):
    DEV = "dev"
    OFFICIAL = "official"
    LOCKBOX = "lockbox"


WARMUP_START = date(2015, 1, 1)
DEV_START = date(2016, 1, 1)
DEV_END = date(2018, 12, 31)
OOS_START = date(2019, 1, 1)
OOS_END = date(2025, 6, 30)
LOCKBOX_START = date(2025, 7, 1)
LOCKBOX_END = date(2026, 10, 23)
FORWARD_START = date(2026, 10, 24)


@dataclass(frozen=True, slots=True)
class PeriodWindow:
    run_type: RunType
    read_start: date
    read_end: date
    eval_start: date
    eval_end: date


PERIOD_WINDOWS: dict[RunType, PeriodWindow] = {
    RunType.DEV: PeriodWindow(RunType.DEV, WARMUP_START, DEV_END, DEV_START, DEV_END),
    RunType.OFFICIAL: PeriodWindow(RunType.OFFICIAL, WARMUP_START, OOS_END, OOS_START, OOS_END),
    RunType.LOCKBOX: PeriodWindow(
        RunType.LOCKBOX,
        WARMUP_START,
        LOCKBOX_END,
        LOCKBOX_START,
        LOCKBOX_END,
    ),
}


class PeriodError(Exception):
    """Acesso negado pela trava temporal."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


def _normalize_run_type(run_type: RunType | str) -> RunType:
    if isinstance(run_type, RunType):
        return run_type
    try:
        return RunType(run_type)
    except ValueError as exc:
        raise PeriodError("UNKNOWN_RUN_TYPE", "run_type desconhecido") from exc


def check_period(
    run_type: RunType | str,
    session_date: date,
    *,
    purpose: str = "read",
    freeze_ref: str | None = None,
) -> None:
    """Valida acesso de leitura ou avaliação para um run retrospectivo."""
    resolved = _normalize_run_type(run_type)

    if isinstance(session_date, datetime) or not isinstance(session_date, date):
        raise PeriodError("INVALID_DATE", "session_date deve ser datetime.date")
    if purpose not in {"read", "evaluate"}:
        raise PeriodError("INVALID_PURPOSE", "purpose deve ser read ou evaluate")

    if resolved is RunType.LOCKBOX and not freeze_ref:
        raise PeriodError(
            "LOCKBOX_NOT_AUTHORIZED",
            "lockbox exige freeze/autorização antes de qualquer acesso",
        )

    window = PERIOD_WINDOWS[resolved]

    if session_date < window.read_start:
        raise PeriodError("READ_BEFORE_FLOOR", "data anterior ao piso de leitura")
    if session_date > window.read_end:
        raise PeriodError("READ_AFTER_RUN_END", "data posterior ao fim do run")

    if purpose == "read":
        return

    if session_date < window.eval_start:
        raise PeriodError("EVAL_BEFORE_RUN_START", "data anterior ao início da avaliação")
    if session_date > window.eval_end:
        raise PeriodError("EVAL_AFTER_RUN_END", "data posterior ao fim da avaliação")
