"""Hashes determinísticos de configuração e arquivo.

O hash semântico cobre apenas o modelo validado e é calculado depois da
varredura de segredos e da política de runtime.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from swingtrade.config.models import Config


def canonical_config_json(config: Config) -> str:
    payload = config.model_dump(mode="json", by_alias=True)
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def semantic_hash(config: Config) -> str:
    canonical = canonical_config_json(config).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()
