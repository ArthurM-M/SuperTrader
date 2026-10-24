from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from swingtrade.storage.manifest import load_manifest, manifest_path
from swingtrade.storage.publication import (
    PublicationError,
    classify_versions,
    commit_publication,
    current_head,
    dataset_manifest_hash,
    prepare_publication,
    reserve_sequence,
    sweep_unreferenced,
)
from tests.m1_helpers import action_row, make_version, publish

T0 = datetime(2026, 1, 5, 12, 0, tzinfo=UTC)
LOGICAL = {"dataset": "corporate_actions", "instrument_id": "ins_1", "action": "SPLIT"}


def _rows(available: datetime = T0) -> list[dict[str, object]]:
    return [
        action_row(
            effective_session=date(2026, 1, 5),
            effective_at=T0,
            available_at=available,
            ingested_at=available,
        )
    ]


def _version(available: datetime = T0, *, payload: str = "a" * 64, key: str | None = None):
    return make_version(
        logical_key=LOGICAL,
        payload_sha256=payload,
        available_at=available,
        ingested_at=available,
        effective_at=T0,
        effective_session=date(2026, 1, 5),
        version_key=key,
    )


def test_chain_starts_at_root_and_links_parents(conn: sqlite3.Connection, tmp_path: Path) -> None:
    first_plan, first_manifest = publish(
        conn, tmp_path, rows=_rows(), versions=[_version()], partition_key="a", published_at=T0
    )
    assert first_plan.parent_manifest_id is None
    assert current_head(conn, "corporate_actions")["manifest_id"] == first_manifest.manifest_id

    later = T0 + timedelta(days=1)
    second_plan, second_manifest = publish(
        conn,
        tmp_path,
        rows=_rows(later),
        versions=[_version(later, payload="b" * 64, key="vk-2")],
        partition_key="b",
        published_at=later,
    )
    assert second_plan.parent_manifest_id == first_manifest.manifest_id
    assert current_head(conn, "corporate_actions")["manifest_id"] == second_manifest.manifest_id


def test_stale_plan_fails_head_check_without_partial_rows(
    conn: sqlite3.Connection, tmp_path: Path
) -> None:
    first_plan, first_manifest = publish(
        conn, tmp_path, rows=_rows(), versions=[_version()], partition_key="a", published_at=T0
    )
    later = T0 + timedelta(days=1)
    stale = prepare_publication(
        conn,
        dataset="corporate_actions",
        schema_version=1,
        manifest_id="f" * 64,
        content_hash="e" * 64,
        row_count=1,
        published_by="tests",
        published_at=later,
        versions=[_version(later, payload="b" * 64, key="vk-2")],
    )
    # outra publicação avança o head depois do plano
    publish(
        conn,
        tmp_path,
        rows=_rows(later),
        versions=[_version(later, payload="c" * 64, key="vk-3")],
        partition_key="b",
        published_at=later,
    )
    with pytest.raises(PublicationError) as exc_info:
        commit_publication(conn, stale, [_version(later, payload="b" * 64, key="vk-2")])
    assert exc_info.value.code == "MANIFEST_HEAD_CONFLICT"
    rows = conn.execute(
        "SELECT COUNT(*) FROM dataset_publications WHERE manifest_id = ?", ("f" * 64,)
    ).fetchone()
    assert rows[0] == 0
    assert first_plan.parent_manifest_id is None
    assert first_manifest.manifest_id


def test_second_root_and_fork_are_rejected(conn: sqlite3.Connection, tmp_path: Path) -> None:
    _, manifest = publish(
        conn, tmp_path, rows=_rows(), versions=[_version()], partition_key="a", published_at=T0
    )
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO dataset_publications (publication_id, dataset, schema_version,"
            " manifest_id, parent_manifest_id, content_hash, row_count, published_at_utc,"
            " published_by, record_hash) VALUES (999, 'corporate_actions', 1, 'root-2', NULL,"
            " 'x', 1, '2026-01-01T00:00:00.000000Z', 'tests', 'h')"
        )
    with pytest.raises(sqlite3.IntegrityError):
        for publication_id, manifest_id in ((1000, "child-1"), (1001, "child-2")):
            conn.execute(
                "INSERT INTO dataset_publications (publication_id, dataset, schema_version,"
                " manifest_id, parent_manifest_id, content_hash, row_count, published_at_utc,"
                " published_by, record_hash) VALUES (?, 'corporate_actions', 1, ?, ?,"
                " 'x', 1, '2026-01-01T00:00:00.000000Z', 'tests', 'h')",
                (publication_id, manifest_id, manifest.manifest_id),
            )


def test_identical_reimport_is_deduplicated(conn: sqlite3.Connection, tmp_path: Path) -> None:
    version = _version()
    _, manifest = publish(
        conn, tmp_path, rows=_rows(), versions=[version], partition_key="a", published_at=T0
    )
    assert classify_versions(conn, [version]) == ()
    stored = load_manifest(manifest_path(tmp_path, "corporate_actions", manifest.manifest_id))
    assert stored.content_hash == manifest.content_hash


def test_authoritative_identity_with_divergent_payload_conflicts(
    conn: sqlite3.Connection, tmp_path: Path
) -> None:
    first = _version(payload="a" * 64, key="vk-authoritative")
    publish(conn, tmp_path, rows=_rows(), versions=[first], partition_key="a", published_at=T0)
    conflicting = _version(payload="b" * 64, key="vk-authoritative")
    with pytest.raises(PublicationError) as exc_info:
        classify_versions(conn, [conflicting])
    assert exc_info.value.code == "SOURCE_VERSION_PAYLOAD_CONFLICT"


def test_backdated_availability_is_rejected(conn: sqlite3.Connection, tmp_path: Path) -> None:
    publish(conn, tmp_path, rows=_rows(), versions=[_version()], partition_key="a", published_at=T0)
    backdated = _version(T0 - timedelta(days=1), payload="b" * 64, key="vk-backdated")
    with pytest.raises(PublicationError) as exc_info:
        classify_versions(conn, [backdated])
    assert exc_info.value.code == "AVAILABILITY_NONMONOTONIC"


def test_reservation_is_durable_and_leaves_gaps(conn: sqlite3.Connection) -> None:
    first = reserve_sequence(conn, "ingest_seq")
    plan = prepare_publication(
        conn,
        dataset="corporate_actions",
        schema_version=1,
        manifest_id="a" * 64,
        content_hash="b" * 64,
        row_count=1,
        published_by="tests",
        published_at=T0,
        versions=[_version()],
    )
    assert plan.ingest_seqs == (first + 1,)
    # plano abandonado: nenhuma linha de ledger, mas a sequência avançou
    next_value = reserve_sequence(conn, "ingest_seq")
    assert next_value == first + 2
    assert conn.execute("SELECT COUNT(*) FROM ingest_ledger").fetchone()[0] == 0
    assert conn.execute("SELECT COUNT(*) FROM dataset_publications").fetchone()[0] == 0


def test_sweep_removes_only_unreferenced_files(conn: sqlite3.Connection, tmp_path: Path) -> None:
    _, manifest = publish(
        conn, tmp_path, rows=_rows(), versions=[_version()], partition_key="a", published_at=T0
    )
    orphan_dir = tmp_path / "corporate_actions" / "v1" / "zzz"
    orphan_dir.mkdir(parents=True)
    (orphan_dir / "orphan.parquet").write_bytes(b"not parquet")
    orphan_manifest = tmp_path / "corporate_actions" / "_manifests" / "orphan.json"
    orphan_manifest.write_text("{}", encoding="utf-8")

    removed = {path.name for path in sweep_unreferenced(tmp_path, conn)}
    assert "orphan.parquet" in removed
    assert "orphan.json" in removed
    assert manifest_path(tmp_path, "corporate_actions", manifest.manifest_id).is_file()


def test_dataset_manifest_hash_tracks_head(conn: sqlite3.Connection, tmp_path: Path) -> None:
    empty = dataset_manifest_hash(conn)
    publish(conn, tmp_path, rows=_rows(), versions=[_version()], partition_key="a", published_at=T0)
    first = dataset_manifest_hash(conn)
    assert empty != first

    later = T0 + timedelta(days=1)
    publish(
        conn,
        tmp_path,
        rows=_rows(later),
        versions=[_version(later, payload="b" * 64, key="vk-2")],
        partition_key="b",
        published_at=later,
    )
    assert dataset_manifest_hash(conn) != first
