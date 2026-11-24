"""Detecção e redação de valores sensíveis.

A redação do logging é defesa em profundidade. A proteção principal do M0 é a
varredura de segredos da configuração, que falha antes de qualquer hash/log.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

REDACTED = "[REDACTED]"

_SECRET_KEY_RE = re.compile(
    r"(?i)(?:^|[._-])"
    r"(?:secret|token|api[_-]?key|apikey|password|passwd|authorization|"
    r"credential|private[_-]?key|access[_-]?key)"
    r"(?:$|[._-])"
)

_SECRET_VALUE_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(r"(?i)\b(?:ALPACA|TIINGO|FINNHUB|FRED)_[A-Z0-9_]*(?:KEY|TOKEN|SECRET)\s*="),
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._~+/=-]{8,}"),
    re.compile(r"(?i)\bbasic\s+[A-Za-z0-9+/=]{8,}"),
    re.compile(r"^PK[A-Z0-9]{16,}$"),
)

_HIGH_ENTROPY_RE = re.compile(r"^[A-Za-z0-9+/_=-]{32,}$")


def is_secret_key(key: str) -> bool:
    """Retorna True quando o nome da chave sugere segredo/credencial."""
    return _SECRET_KEY_RE.search(key) is not None


def contains_secret_value(value: str) -> bool:
    """Heurística conservadora para valores que parecem credenciais."""
    if any(pattern.search(value) for pattern in _SECRET_VALUE_PATTERNS):
        return True
    if _HIGH_ENTROPY_RE.fullmatch(value) is None:
        return False
    return (
        any(char.isupper() for char in value)
        and any(char.islower() for char in value)
        and any(char.isdigit() for char in value)
    )


def redact(value: Any) -> Any:
    """Copia recursiva com chaves/valores sensíveis substituídos."""
    if isinstance(value, Mapping):
        redacted: dict[str, Any] = {}
        for raw_key, raw_value in value.items():
            key = str(raw_key)
            redacted[key] = REDACTED if is_secret_key(key) else redact(raw_value)
        return redacted
    if isinstance(value, (list, tuple)):
        return [redact(item) for item in value]
    if isinstance(value, str) and contains_secret_value(value):
        return REDACTED
    return value
