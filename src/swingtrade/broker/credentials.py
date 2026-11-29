"""Credenciais Alpaca paper lidas do ambiente, nunca expostas.

O arquivo protegido do host (`/etc/swingtrade/paper.env`) é carregado no
ambiente pelo operador ou pelo serviço (`EnvironmentFile=`). Este módulo:

- nunca devolve nem registra o valor de uma chave;
- `repr`/`str` de `BrokerCredentials` são redigidos;
- ausência de chave falha antes de qualquer rede.
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass

from swingtrade.broker.errors import BrokerError

DEFAULT_PREFIX = "ALPACA_PAPER_"


@dataclass(frozen=True, repr=False)
class BrokerCredentials:
    """Par de chaves paper; a representação nunca mostra os valores."""

    key_id: str
    secret_key: str

    def __repr__(self) -> str:
        return "BrokerCredentials(<redacted>)"

    __str__ = __repr__


def _env(environ: Mapping[str, str] | None) -> Mapping[str, str]:
    return os.environ if environ is None else environ


def load_credentials(
    prefix: str = DEFAULT_PREFIX, *, environ: Mapping[str, str] | None = None
) -> BrokerCredentials:
    """Lê as duas chaves paper; falha com código estável se faltar alguma."""
    env = _env(environ)
    key_var = f"{prefix}KEY_ID"
    secret_var = f"{prefix}SECRET_KEY"
    key_id = env.get(key_var, "")
    secret_key = env.get(secret_var, "")
    missing = [name for name, value in ((key_var, key_id), (secret_var, secret_key)) if not value]
    if missing:
        raise BrokerError(
            "ALPACA_CREDENTIALS_MISSING",
            f"credenciais paper ausentes no ambiente: {', '.join(missing)}",
        )
    return BrokerCredentials(key_id=key_id, secret_key=secret_key)


def credential_presence(
    prefix: str = DEFAULT_PREFIX, *, environ: Mapping[str, str] | None = None
) -> dict[str, str]:
    """Presença por nome de variável; nunca devolve o valor."""
    env = _env(environ)
    return {
        f"{prefix}KEY_ID": "present" if env.get(f"{prefix}KEY_ID") else "absent",
        f"{prefix}SECRET_KEY": "present" if env.get(f"{prefix}SECRET_KEY") else "absent",
    }
