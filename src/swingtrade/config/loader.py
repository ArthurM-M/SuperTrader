"""Carregamento de YAML com duplicatas, segredos, schema e perfil M0."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from swingtrade.config.errors import ConfigValidationError
from swingtrade.config.hashing import file_sha256, semantic_hash
from swingtrade.config.models import Config
from swingtrade.config.policy import SafetyProfile, apply_profile
from swingtrade.config.secrets import scan_for_secrets
from swingtrade.strict_yaml import load_unique_mapping


@dataclass(frozen=True, slots=True)
class LoadedConfig:
    config: Config
    path: Path
    file_sha256: str
    semantic_hash: str


def _format_validation_error(exc: ValidationError) -> str:
    parts: list[str] = []
    for error in exc.errors():
        location = ".".join(str(item) for item in error["loc"])
        parts.append(f"{location}: {error['msg']}")
    return "; ".join(parts) if parts else "configuração inválida"


def validate_schema(path: str | Path) -> Config:
    """Valida YAML + segredos + Pydantic, sem aplicar perfil de runtime."""
    resolved = Path(path)
    mapping = load_unique_mapping(resolved)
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
