from __future__ import annotations

from pathlib import Path

from swingtrade.config import load_config
from swingtrade.config.hashing import canonical_config_json, semantic_hash


def test_hash_is_stable(config_path: Path) -> None:
    first = load_config(config_path)
    second = load_config(config_path)
    assert first.semantic_hash == second.semantic_hash
    assert first.file_sha256 == second.file_sha256


def test_comments_do_not_change_semantic_hash(tmp_path: Path, config_path: Path) -> None:
    original = load_config(config_path)
    copy = tmp_path / "config.yaml"
    copy.write_text(
        "# comentário adicionado\n" + config_path.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    changed = load_config(copy)
    assert changed.semantic_hash == original.semantic_hash
    assert changed.file_sha256 != original.file_sha256


def test_value_change_changes_semantic_hash(
    tmp_path: Path,
    config_path: Path,
    valid_mapping: dict,
) -> None:
    original = load_config(config_path)
    valid_mapping["risk"]["initial_cash_usd"] = 901.0
    copy = tmp_path / "config.yaml"
    import yaml

    copy.write_text(yaml.safe_dump(valid_mapping, sort_keys=False), encoding="utf-8")
    changed = load_config(copy)
    assert changed.semantic_hash != original.semantic_hash


def test_canonical_json_is_sorted(config_path: Path) -> None:
    loaded = load_config(config_path)
    canonical = canonical_config_json(loaded.config)
    assert canonical.startswith("{")
    assert '"app"' in canonical
    assert '"pass"' in canonical
    assert semantic_hash(loaded.config) == loaded.semantic_hash
