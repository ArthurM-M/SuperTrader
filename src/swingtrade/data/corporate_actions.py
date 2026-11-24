"""Estrutura de ações corporativas e aritmética normativa da SPEC §2.5.

`effective_session` governa a aplicação por pregão; `effective_at` é o instante
intradiário (derivado da abertura oficial quando a ação é por sessão). A
fórmula normativa não lê timestamps:

    C_prev_same_basis = C_raw[D-1] / q_split
    r0 = ln((P_ref + div_ex) / C_prev_same_basis)

Política conservadora (D-037): um split + um dividendo podem coexistir quando
normalizados para a mesma base; qualquer outra combinação simultânea torna o
ticker inelegível na sessão.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import TYPE_CHECKING, Any

from swingtrade.data.pit import RecordStatus

if TYPE_CHECKING:
    from swingtrade.data.calendar import TradingCalendar


class ActionType(StrEnum):
    SPLIT = "SPLIT"
    CASH_DIVIDEND = "CASH_DIVIDEND"
    SPECIAL_DIVIDEND = "SPECIAL_DIVIDEND"
    SYMBOL_CHANGE = "SYMBOL_CHANGE"
    MERGER_CASH = "MERGER_CASH"
    MERGER_STOCK = "MERGER_STOCK"
    DELISTING = "DELISTING"


DIVIDEND_TYPES = frozenset({ActionType.CASH_DIVIDEND, ActionType.SPECIAL_DIVIDEND})


class CorporateActionError(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True, slots=True)
class CorporateAction:
    instrument_id: str
    action_type: ActionType
    effective_session: date
    available_at: datetime
    ingested_at: datetime
    source: str
    source_record_id: str
    effective_at: datetime | None = None
    ratio_num: Decimal | None = None
    ratio_den: Decimal | None = None
    cash_per_share: Decimal | None = None
    currency: str = "USD"
    status: RecordStatus = RecordStatus.ACTIVE

    def validate(self) -> None:
        for moment, field in (
            (self.available_at, "available_at"),
            (self.ingested_at, "ingested_at"),
        ):
            if moment.tzinfo is None or moment.utcoffset() is None:
                raise CorporateActionError("NAIVE_TIMESTAMP", f"{field} deve ser timezone-aware")
        if self.effective_at is not None and (
            self.effective_at.tzinfo is None or self.effective_at.utcoffset() is None
        ):
            raise CorporateActionError("NAIVE_TIMESTAMP", "effective_at deve ser timezone-aware")
        if self.action_type is ActionType.SPLIT:
            if self.ratio_num is None or self.ratio_den is None:
                raise CorporateActionError("SPLIT_RATIO_MISSING", "split exige razão completa")
            if self.ratio_num <= 0 or self.ratio_den <= 0:
                raise CorporateActionError(
                    "SPLIT_RATIO_INVALID", "razão de split deve ser positiva"
                )
        if self.action_type in DIVIDEND_TYPES:
            if self.cash_per_share is None:
                raise CorporateActionError("DIVIDEND_AMOUNT_MISSING", "dividendo exige valor")
            if self.cash_per_share < 0:
                raise CorporateActionError(
                    "DIVIDEND_AMOUNT_NEGATIVE", "dividendo não pode ser negativo"
                )


def resolve_effective_at(action: CorporateAction, calendar: TradingCalendar) -> datetime:
    """Deriva o instante de aplicação da abertura oficial da sessão, quando ausente."""
    if action.effective_at is not None:
        session = calendar.session(action.effective_session)
        if not (session.open_at <= action.effective_at <= session.close_at):
            raise CorporateActionError(
                "ACTION_OUTSIDE_SESSION", "effective_at fora da sessão declarada"
            )
        return action.effective_at.astimezone(UTC)
    return calendar.session(action.effective_session).open_at


def assert_compatible(actions: Sequence[CorporateAction]) -> None:
    """Aplica a política conservadora de simultaneidade (D-037)."""
    if len(actions) <= 1:
        return
    splits = [a for a in actions if a.action_type is ActionType.SPLIT]
    dividends = [a for a in actions if a.action_type in DIVIDEND_TYPES]
    others = [a for a in actions if a.action_type not in {ActionType.SPLIT, *DIVIDEND_TYPES}]
    if others:
        raise CorporateActionError(
            "CORPORATE_ACTION_CONFLICT", "ação terminal/simbólica simultânea a outra ação"
        )
    if len(splits) > 1:
        raise CorporateActionError("CORPORATE_ACTION_CONFLICT", "mais de um split na mesma sessão")
    if len(dividends) > 1:
        raise CorporateActionError(
            "CORPORATE_ACTION_CONFLICT", "mais de um dividendo na mesma sessão"
        )
    if not (len(splits) == 1 and len(dividends) == 1):
        raise CorporateActionError(
            "CORPORATE_ACTION_CONFLICT", "combinação simultânea não suportada"
        )


def split_factor(actions: Iterable[CorporateAction], session: date) -> Decimal:
    """`q_split`: novas ações por ação antiga efetivas na sessão (1 se não houver)."""
    same_session = [a for a in actions if a.effective_session == session]
    eligible = [
        a
        for a in same_session
        if a.action_type is ActionType.SPLIT and a.status is RecordStatus.ACTIVE
    ]
    if eligible:
        assert_compatible(same_session)
    if not eligible:
        return Decimal(1)
    action = eligible[0]
    assert action.ratio_num is not None and action.ratio_den is not None
    return action.ratio_num / action.ratio_den


def dividend_per_share(actions: Iterable[CorporateAction], session: date) -> Decimal:
    """`div_ex` por ação na base de ações da sessão (0 se não houver)."""
    total = Decimal(0)
    for action in actions:
        if (
            action.action_type in DIVIDEND_TYPES
            and action.effective_session == session
            and action.status is RecordStatus.ACTIVE
        ):
            assert action.cash_per_share is not None
            total += action.cash_per_share
    return total


def same_basis_prev_close(c_prev_raw: Decimal, q_split: Decimal) -> Decimal:
    """`C_prev_same_basis = C_raw[D-1] / q_split` (SPEC §2.5)."""
    if q_split <= 0:
        raise CorporateActionError("SPLIT_RATIO_INVALID", "q_split deve ser positivo")
    return c_prev_raw / q_split


def total_return_r0(p_ref: Decimal, div_ex: Decimal, c_prev_same_basis: Decimal) -> float:
    """`r0 = ln((P_ref + div_ex) / C_prev_same_basis)` (SPEC §2.5)."""
    if c_prev_same_basis <= 0:
        raise CorporateActionError("PREV_CLOSE_INVALID", "fechamento anterior deve ser positivo")
    return math.log(float((p_ref + div_ex) / c_prev_same_basis))


def action_row(action: CorporateAction, *, effective_at: datetime) -> dict[str, Any]:
    """Linha primitiva para persistência em Parquet (sem dependência de polars)."""
    return {
        "instrument_id": action.instrument_id,
        "action_type": str(action.action_type),
        "effective_session": action.effective_session,
        "effective_at": effective_at.astimezone(UTC),
        "available_at": action.available_at.astimezone(UTC),
        "ingested_at": action.ingested_at.astimezone(UTC),
        "source": action.source,
        "source_record_id": action.source_record_id,
        "ratio_num": action.ratio_num,
        "ratio_den": action.ratio_den,
        "cash_per_share": action.cash_per_share,
        "currency": action.currency,
        "record_status": str(action.status),
    }
