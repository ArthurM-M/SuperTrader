"""Erros de configuração sem eco de valores potencialmente sensíveis."""

from __future__ import annotations


class ConfigError(Exception):
    code = "CONFIG_ERROR"

    def __init__(self, message: str, *, path: str | None = None, code: str | None = None) -> None:
        if code is not None:
            self.code = code
        self.message = message
        self.path = path
        suffix = f" ({path})" if path else ""
        super().__init__(f"{self.code}: {message}{suffix}")


class ConfigFileError(ConfigError):
    code = "CONFIG_FILE_ERROR"


class DuplicateKeyError(ConfigError):
    code = "CONFIG_DUPLICATE_KEY"


class SecretDetectedError(ConfigError):
    code = "CONFIG_SECRET_DETECTED"


class ConfigValidationError(ConfigError):
    code = "CONFIG_INVALID"


class PolicyError(ConfigError):
    code = "CONFIG_POLICY_VIOLATION"


class ProfileError(ConfigError):
    code = "PROFILE_NOT_IMPLEMENTED"
