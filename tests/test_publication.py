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


def _prepare(conn: sqlite3.Connection, versions, *, manifest_id: str = "f" * 64):
    return prepare_publication(
        conn,
        dataset="corporate_actions",
        schema_version=1,
        manifest_id=manifest_id,
        content_hash="e" * 64,
        row_count=max(len(versions), 1),
        published_by="tests",
        published_at=T0,
        versions=versions,
    )


def test_prepare_rejects_empty_publication(conn: sqlite3.Connection) -> None:
    before = conn.execute("SELECT next_value FROM sequences WHERE name = 'ingest_seq'").fetchone()[
        0
    ]
    with pytest.raises(PublicationError) as exc_info:
        _prepare(conn, [])
    assert exc_info.value.code == "EMPTY_PUBLICATION"
    after = conn.execute("SELECT next_value FROM sequences WHERE name = 'ingest_seq'").fetchone()[0]
    assert after == before
    assert conn.execute("SELECT COUNT(*) FROM dataset_publications").fetchone()[0] == 0


def test_multi_row_publication_shares_manifest_and_sequences(
    conn: sqlite3.Connection, tmp_path: Path
) -> None:
    second_key = {"dataset": "corporate_actions", "instrument_id": "ins_2", "action": "SPLIT"}
    rows = [
        *_rows(),
        action_row(
            instrument_id="ins_2",
            effective_session=date(2026, 1, 6),
            effective_at=T0,
            available_at=T0,
            ingested_at=T0,
        ),
    ]
    second = make_version(
        logical_key=second_key,
        payload_sha256="b" * 64,
        available_at=T0,
        ingested_at=T0,
        effective_at=T0,
        effective_session=date(2026, 1, 6),
        version_key="vk-two",
    )
    plan, _ = publish(
        conn,
        tmp_path,
        rows=rows,
        versions=[_version(), second],
        partition_key="multi",
        published_at=T0,
    )
    assert plan.ingest_seqs == (1, 2)
    ledger = [
        (int(row[0]), str(row[1]))
        for row in conn.execute(
            "SELECT ingest_seq, manifest_id FROM ingest_ledger ORDER BY ingest_seq"
        )
    ]
    assert ledger == [(1, plan.manifest_id), (2, plan.manifest_id)]
    publications = conn.execute(
        "SELECT manifest_id, row_count FROM dataset_publications"
    ).fetchall()
    assert len(publications) == 1
    assert publications[0]["manifest_id"] == plan.manifest_id
    assert publications[0]["row_count"] == 2


def test_referential_integrity_blocks_unknown_manifest(conn: sqlite3.Connection) -> None:
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO ingest_ledger (ingest_seq, version_key, logical_key_hash, dataset,"
            " logical_key_json, available_at, ingested_at, source, record_status, manifest_id,"
            " payload_sha256, record_hash) VALUES (999, 'vk-orphan', 'h', 'corporate_actions',"
            " '{}', '2026-01-05T12:00:00.000000Z', '2026-01-05T12:00:00.000000Z', 'synthetic',"
            " 'ACTIVE', 'manifesto-inexistente', 'p', 'r')"
        )
    assert conn.execute("SELECT COUNT(*) FROM ingest_ledger").fetchone()[0] == 0


def test_ledger_failure_rolls_back_publication(conn: sqlite3.Connection, tmp_path: Path) -> None:
    publish(
        conn,
        tmp_path,
        rows=_rows(),
        versions=[_version(payload="a" * 64, key="vk-a")],
        partition_key="a",
        published_at=T0,
    )
    head_before = str(current_head(conn, "corporate_actions")["manifest_id"])
    publications_before = conn.execute("SELECT COUNT(*) FROM dataset_publications").fetchone()[0]
    ledger_before = conn.execute("SELECT COUNT(*) FROM ingest_ledger").fetchone()[0]

    later = T0 + timedelta(days=1)
    fresh = _version(later, payload="c" * 64, key="vk-fresh")
    duplicate = make_version(
        logical_key=LOGICAL,
        payload_sha256="a" * 64,
        available_at=later,
        ingested_at=later,
        effective_at=T0,
        effective_session=date(2026, 1, 5),
        version_key="vk-a",
    )
    plan = _prepare(conn, [fresh, duplicate])
    with pytest.raises(PublicationError) as exc_info:
        commit_publication(conn, plan, [fresh, duplicate])
    assert exc_info.value.code == "PUBLICATION_INTEGRITY_ERROR"

    assert conn.execute("SELECT COUNT(*) FROM dataset_publications").fetchone()[0] == (
        publications_before
    )
    assert conn.execute("SELECT COUNT(*) FROM ingest_ledger").fetchone()[0] == ledger_before
    assert (
        conn.execute(
            "SELECT COUNT(*) FROM ingest_ledger WHERE version_key = 'vk-fresh'"
        ).fetchone()[0]
        == 0
    )
    assert str(current_head(conn, "corporate_actions")["manifest_id"]) == head_before


def test_cancellation_reference_validation_fails_closed(
    conn: sqlite3.Connection, tmp_path: Path
) -> None:
    publish(
        conn,
        tmp_path,
        rows=_rows(),
        versions=[_version(payload="a" * 64, key="vk-v1")],
        partition_key="a",
        published_at=T0,
    )
    other_key = {"dataset": "corporate_actions", "instrument_id": "ins_2", "action": "SPLIT"}
    publish(
        conn,
        tmp_path,
        rows=[
            action_row(
                instrument_id="ins_2",
                effective_session=date(2026, 1, 5),
                effective_at=T0,
                available_at=T0,
                ingested_at=T0,
            )
        ],
        versions=[
            make_version(
                logical_key=other_key,
                payload_sha256="b" * 64,
                available_at=T0,
                ingested_at=T0,
                effective_at=T0,
                effective_session=date(2026, 1, 5),
                version_key="vk-other",
            )
        ],
        partition_key="b",
        published_at=T0,
    )
    publications_before = conn.execute("SELECT COUNT(*) FROM dataset_publications").fetchone()[0]

    cases = [
        ("vk-cancel-unknown", "CANCELLED", "ghost", "CANCEL_TARGET_UNKNOWN"),
        ("vk-cancel-self", "CANCELLED", "vk-cancel-self", "CANCEL_TARGET_SELF"),
        ("vk-cancel-cross", "CANCELLED", "vk-other", "CANCEL_TARGET_MISMATCH"),
        ("vk-cancel-active", "ACTIVE", "vk-v1", "CANCEL_STATUS_INCONSISTENT"),
    ]
    for version_key, status, target, expected in cases:
        version = make_version(
            logical_key=LOGICAL,
            payload_sha256=version_key.ljust(64, "d"),
            available_at=T0,
            ingested_at=T0,
            effective_at=T0,
            effective_session=date(2026, 1, 5),
            record_status=status,
            version_key=version_key,
            cancels_version_key=target,
        )
        with pytest.raises(PublicationError) as exc_info:
            _prepare(conn, [version])
        assert exc_info.value.code == expected
    assert conn.execute("SELECT COUNT(*) FROM dataset_publications").fetchone()[0] == (
        publications_before
    )


def test_valid_cancellation_is_published(conn: sqlite3.Connection, tmp_path: Path) -> None:
    publish(
        conn,
        tmp_path,
        rows=_rows(),
        versions=[_version(payload="a" * 64, key="vk-v1")],
        partition_key="a",
        published_at=T0,
    )
    later = T0 + timedelta(days=1)
    cancellation = make_version(
        logical_key=LOGICAL,
        payload_sha256="c" * 64,
        available_at=later,
        ingested_at=later,
        effective_at=T0,
        effective_session=date(2026, 1, 5),
        record_status="CANCELLED",
        version_key="vk-cancel",
        cancels_version_key="vk-v1",
    )
    publish(
        conn,
        tmp_path,
        rows=_rows(later),
        versions=[cancellation],
        partition_key="b",
        published_at=later,
    )
    row = conn.execute(
        "SELECT record_status, cancels_version_key FROM ingest_ledger"
        " WHERE version_key = 'vk-cancel'"
    ).fetchone()
    assert row is not None
    assert row["record_status"] == "CANCELLED"
    assert row["cancels_version_key"] == "vk-v1"
