"""Perfis de segurança de runtime.

O schema compartilhado aceita `campaign_enabled` e `strategy_orders_enabled`
como booleanos. O perfil do M0 exige que ambos sejam false; o M7 poderá criar
um perfil de campanha sob aprovação humana, sem alterar o schema.
"""

from __future__ import annotations

from enum import StrEnum

from swingtrade.config.errors import PolicyError, ProfileError
from swingtrade.config.models import Config


class SafetyProfile(StrEnum):
    M0_GUARDRAILS = "m0_guardrails"


def normalize_profile(profile: SafetyProfile | str) -> SafetyProfile:
    if isinstance(profile, SafetyProfile):
        return profile
    try:
        return SafetyProfile(profile)
    except ValueError as exc:
        raise ProfileError("perfil de segurança desconhecido") from exc


def apply_profile(config: Config, profile: SafetyProfile | str) -> None:
    resolved = normalize_profile(profile)

    if resolved is not SafetyProfile.M0_GUARDRAILS:
        raise ProfileError("perfil de segurança não implementado")

    if config.paper.campaign_enabled is not False:
        raise PolicyError(
            "no M0, campaign_enabled deve ser false",
            path="paper.campaign_enabled",
            code="M0_EXECUTION_FLAGS_MUST_BE_FALSE",
        )
    if config.paper.strategy_orders_enabled is not False:
        raise PolicyError(
            "no M0, strategy_orders_enabled deve ser false",
            path="paper.strategy_orders_enabled",
            code="M0_EXECUTION_FLAGS_MUST_BE_FALSE",
        )
