from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from swingtrade.config import load_config, validate_schema
from swingtrade.config.errors import PolicyError, ProfileError


def test_schema_accepts_true_flags(
    valid_mapping: dict[str, Any],
    write_config: Callable[..., Path],
) -> None:
    valid_mapping["paper"]["campaign_enabled"] = True
    valid_mapping["paper"]["strategy_orders_enabled"] = True
    config = validate_schema(write_config(valid_mapping))
    assert config.paper.campaign_enabled is True
    assert config.paper.strategy_orders_enabled is True


@pytest.mark.parametrize(
    ("field", "path"),
    [
        ("campaign_enabled", "paper.campaign_enabled"),
        ("strategy_orders_enabled", "paper.strategy_orders_enabled"),
    ],
)
def test_m0_profile_rejects_enabled_flags(
    field: str,
    path: str,
    valid_mapping: dict[str, Any],
    write_config: Callable[..., Path],
) -> None:
    valid_mapping["paper"][field] = True
    config_file = write_config(valid_mapping)
    with pytest.raises(PolicyError) as exc_info:
        load_config(config_file)
    assert exc_info.value.code == "M0_EXECUTION_FLAGS_MUST_BE_FALSE"
    assert exc_info.value.path == path


def test_default_profile_is_m0(config_path: Path) -> None:
    loaded = load_config(config_path)
    assert loaded.config.paper.campaign_enabled is False
    assert loaded.config.paper.strategy_orders_enabled is False


def test_unknown_profile_rejected(config_path: Path) -> None:
    with pytest.raises(ProfileError) as exc_info:
        load_config(config_path, profile="m7")
    assert exc_info.value.code == "PROFILE_NOT_IMPLEMENTED"


def test_policy_runs_before_hashes(
    valid_mapping: dict[str, Any],
    write_config: Callable[..., Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import swingtrade.config.loader as loader_module

    valid_mapping["paper"]["campaign_enabled"] = True
    config_file = write_config(valid_mapping)

    called = {"semantic": 0, "file": 0}

    def fake_semantic(config: object) -> str:
        called["semantic"] += 1
        return "hash"

    def fake_file(path: Path) -> str:
        called["file"] += 1
        return "filehash"

    monkeypatch.setattr(loader_module, "semantic_hash", fake_semantic)
    monkeypatch.setattr(loader_module, "file_sha256", fake_file)

    with pytest.raises(PolicyError):
        loader_module.load_config(config_file)
    assert called == {"semantic": 0, "file": 0}
