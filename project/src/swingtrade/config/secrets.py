"""Varredura de segredos na configuração bruta.

Roda antes da validação Pydantic, do hash e do logging. Em caso de falha, a
mensagem contém apenas o caminho da chave, nunca o valor.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from swingtrade.config.errors import SecretDetectedError
from swingtrade.core.redaction import contains_secret_value, is_secret_key

ALLOWED_SECRET_KEY_PATHS = frozenset({"backup.include_secrets", "broker.credentials_env_prefix"})
_ENV_PREFIX_RE = re.compile(r"^[A-Z][A-Z0-9_]*$")


def scan_for_secrets(mapping: Mapping[str, Any]) -> None:
    """Percorre o mapa YAML e falha no primeiro indício de segredo."""
    _walk(mapping, "")


def _walk(value: Any, path: str) -> None:
    if isinstance(value, Mapping):
        for raw_key, child in value.items():
            key = str(raw_key)
            child_path = f"{path}.{key}" if path else key
            _check_key(key, child_path, child)
            _walk(child, child_path)
        return

    if isinstance(value, list):
        for index, child in enumerate(value):
            _walk(child, f"{path}[{index}]")
        return

    if (
        isinstance(value, str)
        and path not in ALLOWED_SECRET_KEY_PATHS
        and contains_secret_value(value)
    ):
        raise SecretDetectedError(
            "valor com aparência de credencial na configuração",
            path=path,
            code="CONFIG_SECRET_VALUE_DETECTED",
        )


def _check_key(key: str, path: str, value: Any) -> None:
    if path == "backup.include_secrets":
        if value is not False:
            raise SecretDetectedError(
                "backup.include_secrets deve ser false",
                path=path,
                code="CONFIG_SECRET_FLAG_INVALID",
            )
        return

    if path == "broker.credentials_env_prefix":
        if not isinstance(value, str) or _ENV_PREFIX_RE.fullmatch(value) is None:
            raise SecretDetectedError(
                "credentials_env_prefix deve ser um prefixo de variável válido",
                path=path,
                code="CONFIG_CREDENTIAL_PREFIX_INVALID",
            )
        return

    if is_secret_key(key):
        raise SecretDetectedError(
            "chave de segredo proibida na configuração",
            path=path,
            code="CONFIG_SECRET_KEY_FORBIDDEN",
        )
