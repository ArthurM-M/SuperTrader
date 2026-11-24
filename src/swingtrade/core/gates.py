"""Os cinco estados normativos do Gate 1 (nenhum cálculo de gate no M0)."""

from __future__ import annotations

from enum import StrEnum


class G1Status(StrEnum):
    PASS = "PASS"
    PASS_EXPLORATORY = "PASS_EXPLORATORY"
    NOT_PROVEN = "NOT_PROVEN"
    FAIL = "FAIL"
    INCONCLUSIVE = "INCONCLUSIVE"


class G1StatusError(ValueError):
    """Status G1 desconhecido."""


def parse_g1_status(value: str) -> G1Status:
    try:
        return G1Status(value)
    except ValueError as exc:
        raise G1StatusError("status G1 desconhecido") from exc
