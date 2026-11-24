"""Configuração tipada, varredura de segredos e política do M0."""

from swingtrade.config.errors import (
    ConfigError,
    ConfigFileError,
    ConfigValidationError,
    DuplicateKeyError,
    PolicyError,
    ProfileError,
    SecretDetectedError,
)
from swingtrade.config.loader import LoadedConfig, load_config, validate_schema
from swingtrade.config.policy import SafetyProfile

__all__ = [
    "ConfigError",
    "ConfigFileError",
    "ConfigValidationError",
    "DuplicateKeyError",
    "LoadedConfig",
    "PolicyError",
    "ProfileError",
    "SafetyProfile",
    "SecretDetectedError",
    "load_config",
    "validate_schema",
]
