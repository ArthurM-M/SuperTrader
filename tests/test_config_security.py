from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from swingtrade.config import load_config, validate_schema
from swingtrade.config.errors import SecretDetectedError


def test_current_config_has_no_secrets(config_path: Path) -> None:
    loaded = load_config(config_path)
    assert "ALPACA_PAPER_SECRET_KEY" not in repr(loaded.config)


@pytest.mark.parametrize(
    ("path", "value", "code"),
    [
        ("broker.api_key", "x", "CONFIG_SECRET_KEY_FORBIDDEN"),
        ("data.providers.token", "x", "CONFIG_SECRET_KEY_FORBIDDEN"),
        ("paper.password", "x", "CONFIG_SECRET_KEY_FORBIDDEN"),
        ("app.authorization", "x", "CONFIG_SECRET_KEY_FORBIDDEN"),
    ],
)
def test_secret_keys_are_rejected(
    path: str,
    value: str,
    code: str,
    valid_mapping: dict[str, Any],
    write_config: Callable[..., Path],
) -> None:
    node = valid_mapping
    parts = path.split(".")
    for part in parts[:-1]:
        node = node[part]
    node[parts[-1]] = value

    config_file = write_config(valid_mapping)
    with pytest.raises(SecretDetectedError) as exc_info:
        validate_schema(config_file)
    assert exc_info.value.code == code


@pytest.mark.parametrize(
    "secret",
    [
        "ALPACA_PAPER_SECRET_KEY=abc123",
        "Bearer abcdefghijklmnop",
        "PK" + ("A" * 20),
    ],
)
def test_secret_values_are_rejected_in_normal_fields(
    secret: str,
    valid_mapping: dict[str, Any],
    write_config: Callable[..., Path],
) -> None:
    valid_mapping["paper"]["campaign_label"] = secret
    config_file = write_config(valid_mapping)
    with pytest.raises(SecretDetectedError) as exc_info:
        validate_schema(config_file)
    assert exc_info.value.code == "CONFIG_SECRET_VALUE_DETECTED"


def test_include_secrets_true_is_rejected(
    valid_mapping: dict[str, Any],
    write_config: Callable[..., Path],
) -> None:
    valid_mapping["backup"]["include_secrets"] = True
    config_file = write_config(valid_mapping)
    with pytest.raises(SecretDetectedError) as exc_info:
        validate_schema(config_file)
    assert exc_info.value.code == "CONFIG_SECRET_FLAG_INVALID"


def test_credentials_prefix_must_be_safe(
    valid_mapping: dict[str, Any],
    write_config: Callable[..., Path],
) -> None:
    valid_mapping["broker"]["credentials_env_prefix"] = "bad prefix"
    config_file = write_config(valid_mapping)
    with pytest.raises(SecretDetectedError) as exc_info:
        validate_schema(config_file)
    assert exc_info.value.code == "CONFIG_CREDENTIAL_PREFIX_INVALID"


def test_error_message_never_echoes_secret(
    valid_mapping: dict[str, Any],
    write_config: Callable[..., Path],
    sentinel: str,
) -> None:
    valid_mapping["paper"]["campaign_label"] = f"ALPACA_PAPER_SECRET_KEY={sentinel}"
    config_file = write_config(valid_mapping)
    with pytest.raises(SecretDetectedError) as exc_info:
        validate_schema(config_file)
    assert sentinel not in str(exc_info.value)
    assert exc_info.value.path == "paper.campaign_label"


def test_secret_scan_runs_before_schema_validation(
    valid_mapping: dict[str, Any],
    write_config: Callable[..., Path],
) -> None:
    valid_mapping["broker"]["api_key"] = "x"
    valid_mapping["app"]["mode"] = "live"
    config_file = write_config(valid_mapping)
    with pytest.raises(SecretDetectedError):
        validate_schema(config_file)


def test_environment_is_not_read(
    config_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    sentinel: str,
) -> None:
    monkeypatch.setenv("ALPACA_PAPER_SECRET_KEY", sentinel)
    loaded = load_config(config_path)
    assert sentinel not in repr(loaded.config)
    assert sentinel not in loaded.semantic_hash


def test_dotenv_is_not_read(
    tmp_path: Path,
    valid_mapping: dict[str, Any],
    write_config: Callable[..., Path],
    sentinel: str,
) -> None:
    (tmp_path / ".env").write_text(f"ALPACA_PAPER_SECRET_KEY={sentinel}\n", encoding="utf-8")
    config_file = write_config(valid_mapping)
    loaded = load_config(config_file)
    assert sentinel not in repr(loaded.config)
