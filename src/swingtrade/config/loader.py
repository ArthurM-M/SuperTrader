"""Carregamento de YAML com duplicatas, segredos, schema e perfil M0."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml
from pydantic import ValidationError
from yaml.constructor import ConstructorError
from yaml.nodes import MappingNode
from yaml.resolver import BaseResolver

from swingtrade.config.errors import (
    ConfigFileError,
    ConfigValidationError,
    DuplicateKeyError,
)
from swingtrade.config.hashing import file_sha256, semantic_hash
from swingtrade.config.models import Config
from swingtrade.config.policy import SafetyProfile, apply_profile
from swingtrade.config.secrets import scan_for_secrets


class _UniqueKeyLoader(yaml.SafeLoader):
    """SafeLoader que recusa chaves duplicadas em qualquer mapa."""


def _construct_mapping(
    loader: _UniqueKeyLoader,
    node: MappingNode,
    deep: bool = False,
) -> dict[str, Any]:
    loader.flatten_mapping(node)
    mapping: dict[str, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if not isinstance(key, str):
            raise ConstructorError(
                "while constructing a mapping",
                node.start_mark,
                "chaves devem ser strings",
                key_node.start_mark,
            )
        if key in mapping:
            raise DuplicateKeyError(
                f"chave duplicada no YAML: {key}",
                path=f"line {key_node.start_mark.line + 1}",
            )
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


_UniqueKeyLoader.add_constructor(BaseResolver.DEFAULT_MAPPING_TAG, _construct_mapping)


@dataclass(frozen=True, slots=True)
class LoadedConfig:
    config: Config
    path: Path
    file_sha256: str
    semantic_hash: str


def _load_mapping(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise ConfigFileError("arquivo de configuração não encontrado", path=str(path))
    try:
        raw = path.read_bytes()
        text = raw.decode("utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        raise ConfigFileError("não foi possível ler a configuração", path=str(path)) from exc

    try:
        loaded = yaml.load(text, Loader=_UniqueKeyLoader)
    except DuplicateKeyError:
        raise
    except yaml.YAMLError as exc:
        raise ConfigFileError("YAML inválido", path=str(path)) from exc

    if not isinstance(loaded, dict):
        raise ConfigFileError("raiz da configuração deve ser um mapa", path=str(path))
    return loaded


def _format_validation_error(exc: ValidationError) -> str:
    parts: list[str] = []
    for error in exc.errors():
        location = ".".join(str(item) for item in error["loc"])
        parts.append(f"{location}: {error['msg']}")
    return "; ".join(parts) if parts else "configuração inválida"


def validate_schema(path: str | Path) -> Config:
    """Valida YAML + segredos + Pydantic, sem aplicar perfil de runtime."""
    resolved = Path(path)
    mapping = _load_mapping(resolved)
    scan_for_secrets(mapping)
    try:
        return Config.model_validate(mapping)
    except ValidationError as exc:
        raise ConfigValidationError(
            _format_validation_error(exc),
            path=str(resolved),
        ) from exc


def load_config(
    path: str | Path = "config.yaml",
    *,
    profile: SafetyProfile | str = SafetyProfile.M0_GUARDRAILS,
) -> LoadedConfig:
    """Carrega, valida, aplica o perfil e só então calcula hashes."""
    resolved = Path(path)
    config = validate_schema(resolved)
    apply_profile(config, profile)
    return LoadedConfig(
        config=config,
        path=resolved,
        file_sha256=file_sha256(resolved),
        semantic_hash=semantic_hash(config),
    )
