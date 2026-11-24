"""Planejamento puro das etapas diárias (SPEC §9.4).

Nenhum timer, thread ou loop é criado aqui. `plan_session` devolve instantes
absolutos em UTC derivados do fechamento oficial da sessão; `decide` compara um
relógio injetado com a janela autorizada. Janela perdida vira `MISSED_WINDOW`,
nunca catch-up.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from enum import StrEnum

from swingtrade.data.calendar import EXCHANGE_TZ, TradingCalendar


class Step(StrEnum):
    PREOPEN_INGEST = "PREOPEN_INGEST"
    VIX_SNAPSHOT = "VIX_SNAPSHOT"
    SIGNAL_BAR = "SIGNAL_BAR"
    PIPELINE = "PIPELINE"
    ORDERS = "ORDERS"
    EMERGENCY_EXIT = "EMERGENCY_EXIT"
    CLOSE_RECONCILE = "CLOSE_RECONCILE"
    POSTCLOSE_RECONCILE = "POSTCLOSE_RECONCILE"
    DAILY_REPORT = "DAILY_REPORT"


class StepDecision(StrEnum):
    NOT_YET = "NOT_YET"
    EXECUTE = "EXECUTE"
    MISSED_WINDOW = "MISSED_WINDOW"


@dataclass(frozen=True, slots=True)
class StepSpec:
    """Âncoras normativas; valores fixos citam a SPEC, offsets vêm do calendário."""

    step: Step
    anchor_fixed_et: time | None = None
    anchor_close_offset_min: int | None = None
    deadline_fixed_et: time | None = None
    deadline_close_offset_min: int | None = None
    deadline_after_anchor_seconds: int | None = None


# DAILY_REPORT: elegível em close+15, prazo absoluto close+45 (D-032).
STEP_SPECS: tuple[StepSpec, ...] = (
    StepSpec(Step.PREOPEN_INGEST, anchor_fixed_et=time(6, 0), deadline_after_anchor_seconds=600),
    StepSpec(Step.VIX_SNAPSHOT, anchor_fixed_et=time(10, 0), deadline_fixed_et=time(15, 0)),
    StepSpec(Step.SIGNAL_BAR, anchor_close_offset_min=-40, deadline_close_offset_min=-22),
    StepSpec(Step.PIPELINE, anchor_close_offset_min=-22, deadline_close_offset_min=-15),
    StepSpec(Step.ORDERS, anchor_close_offset_min=-15, deadline_close_offset_min=-2),
    StepSpec(Step.EMERGENCY_EXIT, anchor_close_offset_min=-2, deadline_close_offset_min=0),
    StepSpec(Step.CLOSE_RECONCILE, anchor_close_offset_min=5, deadline_close_offset_min=10),
    StepSpec(Step.POSTCLOSE_RECONCILE, anchor_close_offset_min=10, deadline_close_offset_min=15),
    StepSpec(Step.DAILY_REPORT, anchor_close_offset_min=15, deadline_close_offset_min=45),
)


@dataclass(frozen=True, slots=True)
class ScheduledStep:
    session_date: date
    step: Step
    anchor_utc: datetime
    deadline_utc: datetime

    def decide(self, now: datetime) -> StepDecision:
        if now.tzinfo is None or now.utcoffset() is None:
            raise ValueError("now deve ser timezone-aware")
        moment = now.astimezone(UTC)
        if moment < self.anchor_utc:
            return StepDecision.NOT_YET
        if moment >= self.deadline_utc:
            return StepDecision.MISSED_WINDOW
        return StepDecision.EXECUTE


def _fixed_et(session_date: date, value: time) -> datetime:
    return datetime.combine(session_date, value, tzinfo=EXCHANGE_TZ).astimezone(UTC)


def plan_session(
    calendar: TradingCalendar,
    session_date: date,
    *,
    ingest_deadline_seconds: int = 600,
) -> tuple[ScheduledStep, ...]:
    """Plano determinístico; lista vazia em feriado, fim de semana ou domingo."""
    if not calendar.is_session(session_date):
        return ()
    session = calendar.session(session_date)
    planned: list[ScheduledStep] = []
    for spec in STEP_SPECS:
        if spec.anchor_fixed_et is not None:
            anchor = _fixed_et(session_date, spec.anchor_fixed_et)
        else:
            assert spec.anchor_close_offset_min is not None
            anchor = session.offset_from_close(spec.anchor_close_offset_min)

        if spec.deadline_after_anchor_seconds is not None:
            deadline = anchor + timedelta(
                seconds=(
                    ingest_deadline_seconds
                    if spec.step is Step.PREOPEN_INGEST
                    else spec.deadline_after_anchor_seconds
                )
            )
        elif spec.deadline_fixed_et is not None:
            # Prazos fixos em ET nunca podem ultrapassar o fechamento oficial.
            deadline = min(_fixed_et(session_date, spec.deadline_fixed_et), session.close_at)
        else:
            assert spec.deadline_close_offset_min is not None
            deadline = session.offset_from_close(spec.deadline_close_offset_min)

        if deadline <= anchor:
            raise ValueError(f"janela inválida para {spec.step}")
        planned.append(
            ScheduledStep(
                session_date=session_date,
                step=spec.step,
                anchor_utc=anchor,
                deadline_utc=deadline,
            )
        )
    return tuple(planned)


def next_wakeup(plan: tuple[ScheduledStep, ...], now: datetime) -> datetime | None:
    """Próximo instante relevante (puro); o runtime agenda, não faz polling."""
    moment = now.astimezone(UTC)
    upcoming = [entry.anchor_utc for entry in plan if entry.anchor_utc > moment]
    return min(upcoming) if upcoming else None


def plan_payload(plan: tuple[ScheduledStep, ...]) -> list[dict[str, str | bool]]:
    return [
        {
            "step": str(entry.step),
            "anchor_utc": entry.anchor_utc.isoformat(timespec="seconds"),
            "anchor_et": entry.anchor_utc.astimezone(EXCHANGE_TZ).isoformat(timespec="minutes"),
            "deadline_utc": entry.deadline_utc.isoformat(timespec="seconds"),
            "deadline_et": entry.deadline_utc.astimezone(EXCHANGE_TZ).isoformat(timespec="minutes"),
        }
        for entry in plan
    ]
