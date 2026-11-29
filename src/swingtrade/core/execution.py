"""Guard de execução paper e inventário de métodos mutantes do SDK.

O M0 não envia ordens. Este módulo existe para que qualquer envio futuro
(M2b/M7) seja obrigatoriamente precedido pelos controles de segurança.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Literal
from urllib.parse import urlsplit

if TYPE_CHECKING:
    from swingtrade.config.models import Config

PAPER_HOST = "paper-api.alpaca.markets"
PAPER_ENDPOINT = f"https://{PAPER_HOST}"
PAPER_HOST_ALLOWLIST: tuple[str, ...] = (PAPER_HOST,)

# Métodos do SDK que podem criar, alterar ou cancelar ordens/posições.
ORDER_MUTATING_SDK_METHODS: frozenset[str] = frozenset(
    {
        "submit_order",
        "cancel_order",
        "cancel_order_by_id",
        "replace_order",
        "replace_order_by_id",
        "close_position",
        "close_all_positions",
        "cancel_all_orders",
    }
)

# Somente o adaptador controlado do M2b pode chamar métodos mutantes.
ORDER_CAPABLE_MODULES: frozenset[str] = frozenset({"swingtrade.broker.controlled_order"})

ExecutionIntent = Literal["strategy", "controlled_test"]


class ExecutionGuardError(Exception):
    """Violação de um controle obrigatório de execução paper."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True, slots=True)
class ExecutionControls:
    mode: str
    live_enabled: bool
    paper_only: bool
    endpoint: str
    host_allowlist: tuple[str, ...]
    campaign_enabled: bool
    strategy_orders_enabled: bool


def _validate_paper_endpoint(endpoint: str) -> None:
    try:
        parts = urlsplit(endpoint)
        port = parts.port
    except ValueError as exc:
        raise ExecutionGuardError(
            "EXECUTION_ENDPOINT_NOT_PAPER", "URL de endpoint inválida"
        ) from exc
    if (
        parts.scheme != "https"
        or parts.hostname != PAPER_HOST
        or port not in (None, 443)
        or parts.username is not None
        or parts.password is not None
        or parts.path not in ("", "/")
        or parts.query
        or parts.fragment
    ):
        raise ExecutionGuardError(
            "EXECUTION_ENDPOINT_NOT_PAPER",
            "somente o endpoint paper fixo é permitido",
        )


def require_paper_execution(
    controls: ExecutionControls,
    intent: ExecutionIntent,
    *,
    controlled_test_authorized: bool = False,
) -> None:
    """Falha fechado se qualquer controle paper obrigatório estiver ausente."""
    if controls.mode != "paper":
        raise ExecutionGuardError("EXECUTION_MODE_NOT_PAPER", "modo diferente de paper")
    if controls.live_enabled is not False:
        raise ExecutionGuardError("EXECUTION_LIVE_ENABLED", "live_enabled deve ser false")
    if controls.paper_only is not True:
        raise ExecutionGuardError("EXECUTION_NOT_PAPER_ONLY", "paper_only deve ser true")

    _validate_paper_endpoint(controls.endpoint)

    if tuple(controls.host_allowlist) != PAPER_HOST_ALLOWLIST:
        raise ExecutionGuardError(
            "EXECUTION_HOST_ALLOWLIST_INVALID",
            "allowlist deve conter somente o host paper fixo",
        )

    if intent == "controlled_test":
        if controlled_test_authorized is not True:
            raise ExecutionGuardError(
                "EXECUTION_CONTROLLED_TEST_NOT_AUTHORIZED",
                "ordem controlada exige autorização específica do M2b",
            )
        if controls.campaign_enabled is not False:
            raise ExecutionGuardError(
                "EXECUTION_CONTROLLED_TEST_NOT_AUTHORIZED",
                "teste controlado não pode iniciar campanha",
            )
        if controls.strategy_orders_enabled is not False:
            raise ExecutionGuardError(
                "EXECUTION_CONTROLLED_TEST_NOT_AUTHORIZED",
                "teste controlado não pode habilitar ordens da estratégia",
            )
        return
    if intent != "strategy":
        raise ExecutionGuardError("EXECUTION_INTENT_INVALID", "intenção de execução desconhecida")

    if controls.campaign_enabled is not True:
        raise ExecutionGuardError("EXECUTION_CAMPAIGN_DISABLED", "campanha não habilitada")
    if controls.strategy_orders_enabled is not True:
        raise ExecutionGuardError(
            "EXECUTION_STRATEGY_ORDERS_DISABLED",
            "ordens da estratégia não habilitadas",
        )


def controls_from_config(config: Config) -> ExecutionControls:
    return ExecutionControls(
        mode=config.app.mode,
        live_enabled=config.app.live_enabled,
        paper_only=config.broker.paper_only,
        endpoint=config.broker.fixed_paper_endpoint,
        host_allowlist=tuple(config.broker.trading_host_allowlist),
        campaign_enabled=config.paper.campaign_enabled,
        strategy_orders_enabled=config.paper.strategy_orders_enabled,
    )
