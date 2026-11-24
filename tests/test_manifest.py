from __future__ import annotations

from pathlib import Path

import pytest

from swingtrade.storage.manifest import (
    DatasetManifest,
    ManifestError,
    atomic_no_clobber,
    dataset_set_hash,
    load_manifest,
    manifest_id_for,
    manifest_path,
    write_manifest,
)


def _manifest(
    dataset: str, *, content_hash: str = "c" * 64, parent: str | None = None
) -> DatasetManifest:
    manifest_id = manifest_id_for(
        dataset=dataset,
        schema_version=1,
        partition_key="2026",
        content_hash=content_hash,
        parent_manifest_id=parent,
        row_count=1,
    )
    return DatasetManifest(
        dataset=dataset,
        schema_version=1,
        partition_key="2026",
        content_hash=content_hash,
        manifest_id=manifest_id,
        row_count=1,
        file_name=f"{content_hash}.parquet",
        file_sha256="f" * 64,
        columns=("a", "b"),
        generated_at_utc="2026-10-24T00:00:00.000000Z",
        parent_manifest_id=parent,
    )


def test_manifest_ids_and_paths_never_collide_across_datasets(tmp_path: Path) -> None:
    left = _manifest("corporate_actions")
    right = _manifest("trading_calendar")
    assert left.manifest_id != right.manifest_id
    left_path = write_manifest(tmp_path, left)
    right_path = write_manifest(tmp_path, right)
    assert left_path != right_path
    assert left_path.parent.parent.name == "corporate_actions"
    assert right_path.parent.parent.name == "trading_calendar"
    assert load_manifest(left_path).dataset == "corporate_actions"
    assert load_manifest(right_path).dataset == "trading_calendar"


def test_manifest_write_is_idempotent_and_never_overwrites(tmp_path: Path) -> None:
    manifest = _manifest("corporate_actions")
    first = write_manifest(tmp_path, manifest)
    second = write_manifest(tmp_path, manifest)
    assert first == second
    target = manifest_path(tmp_path, manifest.dataset, manifest.manifest_id)
    with pytest.raises(ManifestError) as exc_info:
        atomic_no_clobber(target, b'{"tampered": true}\n')
    assert exc_info.value.code == "MANIFEST_CONFLICT"


def test_dataset_set_hash_is_order_independent_and_distinct() -> None:
    left = dataset_set_hash([("corporate_actions", 1, "a" * 64), ("trading_calendar", 1, "b" * 64)])
    same = dataset_set_hash([("trading_calendar", 1, "b" * 64), ("corporate_actions", 1, "a" * 64)])
    changed = dataset_set_hash([("corporate_actions", 1, "a" * 64)])
    assert left == same
    assert left != changed
