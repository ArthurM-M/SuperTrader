"""Cliente Alpaca Paper estritamente read-only (M2a).

Camadas de proteção:

- `require_paper_readonly` recusa configuração que não seja paper/endpoint fixo;
- `TradingClient(..., paper=True)` fixa a base URL paper no SDK (sem URL do usuário);
- `_require_paper_base_url` confere, em profundidade, que a base URL final é o
  endpoint paper fixo;
- apenas métodos de leitura são chamados; nenhum método de ordem é importado,
  chamado ou exposto.
"""

from __future__ import annotations

from typing import Any

from alpaca.common.enums import BaseURL
from alpaca.data.historical import StockHistoricalDataClient
from alpaca.trading.client import TradingClient

from swingtrade.broker.credentials import BrokerCredentials, load_credentials
from swingtrade.broker.errors import BrokerError
from swingtrade.config.models import Config
from swingtrade.core.execution import PAPER_ENDPOINT, PAPER_HOST_ALLOWLIST

PAPER_DATA_ENDPOINT = "https://data.alpaca.markets"


def require_paper_readonly(config: Config) -> None:
    """Valida os guardrails de transporte paper sem exigir campanha/ordens."""
    if config.app.mode != "paper":
        raise BrokerError("EXECUTION_MODE_NOT_PAPER", "modo diferente de paper")
    if config.app.live_enabled is not False:
        raise BrokerError("EXECUTION_LIVE_ENABLED", "live_enabled deve ser false")
    if config.broker.paper_only is not True:
        raise BrokerError("EXECUTION_NOT_PAPER_ONLY", "paper_only deve ser true")
    if config.broker.fixed_paper_endpoint != PAPER_ENDPOINT:
        raise BrokerError(
            "EXECUTION_ENDPOINT_NOT_PAPER", "somente o endpoint paper fixo é permitido"
        )
    if tuple(config.broker.trading_host_allowlist) != PAPER_HOST_ALLOWLIST:
        raise BrokerError(
            "EXECUTION_HOST_ALLOWLIST_INVALID", "allowlist deve conter somente o host paper"
        )


def _require_paper_base_url(client: Any) -> None:
    """Defesa em profundidade: a base URL efetiva precisa ser o endpoint paper."""
    base = getattr(client, "_base_url", None)
    value = getattr(base, "value", base)
    if value != PAPER_ENDPOINT:
        raise BrokerError(
            "ALPACA_ENDPOINT_NOT_PAPER", "cliente não aponta para o endpoint paper fixo"
        )


def build_paper_client(
    config: Config, *, credentials: BrokerCredentials | None = None
) -> TradingClient:
    """Constrói o cliente paper read-only; falha antes da rede se faltar chave."""
    require_paper_readonly(config)
    creds = (
        credentials
        if credentials is not None
        else load_credentials(config.broker.credentials_env_prefix)
    )
    client = TradingClient(creds.key_id, creds.secret_key, paper=True)
    _require_paper_base_url(client)
    return client


def build_paper_data_client(
    config: Config,
    *,
    credentials: BrokerCredentials | None = None,
) -> StockHistoricalDataClient:
    """Constrói cliente de cotações no endpoint oficial fixo da Alpaca."""
    require_paper_readonly(config)
    creds = (
        credentials
        if credentials is not None
        else load_credentials(config.broker.credentials_env_prefix)
    )
    client = StockHistoricalDataClient(creds.key_id, creds.secret_key)
    base = getattr(client, "_base_url", None)
    value = getattr(base, "value", base)
    if value != BaseURL.DATA.value or value != PAPER_DATA_ENDPOINT:
        raise BrokerError(
            "ALPACA_DATA_ENDPOINT_INVALID",
            "cliente de cotações não aponta para o endpoint Alpaca fixo",
        )
    return client
