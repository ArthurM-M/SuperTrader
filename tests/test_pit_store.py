from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import pytest

from swingtrade.data.pit import PitError, logical_key_hash
from swingtrade.storage.pit_store import (
    effective_as_of,
    known_as_of,
    known_not_effective_as_of,
    load_versions,
    version_frame,
    visible_versions,
)
from tests.m1_helpers import action_row, make_version, publish

T0 = datetime(2026, 1, 5, 12, 0, tzinfo=UTC)
T1 = T0 + timedelta(days=10)
LOGICAL = {"dataset": "corporate_actions", "instrument_id": "ins_1", "action": "SPLIT"}


def _key_hash() -> str:
    return logical_key_hash(LOGICAL)


def _rows(
    *, instrument: str, available: datetime, effective_session: date
) -> list[dict[str, object]]:
    return [
        action_row(
            instrument_id=instrument,
            effective_session=effective_session,
            effective_at=datetime(2026, 1, 5, 14, 30, tzinfo=UTC),
            available_at=available,
            ingested_at=available,
        )
    ]


def _version(*, available: datetime, effective_session: date, key: str, payload: str):
    return make_version(
        logical_key=LOGICAL,
        payload_sha256=payload,
        available_at=available,
        ingested_at=available,
        effective_at=datetime(2026, 1, 5, 14, 30, tzinfo=UTC),
        effective_session=effective_session,
        version_key=key,
    )


def _publish_two(conn: sqlite3.Connection, root: Path) -> None:
    publish(
        conn,
        root,
        rows=_rows(instrument="ins_old", available=T0, effective_session=date(2026, 1, 2)),
        versions=[
            _version(
                available=T0, effective_session=date(2026, 1, 2), key="vk-v1", payload="a" * 64
            )
        ],
        partition_key="v1",
        published_at=T0,
    )
    publish(
        conn,
        root,
        rows=_rows(instrument="ins_new", available=T1, effective_session=date(2026, 2, 2)),
        versions=[
            _version(
                available=T1, effective_session=date(2026, 2, 2), key="vk-v2", payload="b" * 64
            )
        ],
        partition_key="v2",
        published_at=T1,
    )


def test_known_as_of_never_sees_the_future(conn: sqlite3.Connection, tmp_path: Path) -> None:
    _publish_two(conn, tmp_path)
    assert known_as_of(conn, logical_key_hash=_key_hash(), t=T0).version_key == "vk-v1"
    assert known_as_of(conn, logical_key_hash=_key_hash(), t=T1).version_key == "vk-v2"
    with pytest.raises(PitError) as exc_info:
        known_as_of(conn, logical_key_hash=_key_hash(), t=T0 - timedelta(days=1))
    assert exc_info.value.code == "NOT_KNOWN"


def test_effective_as_of_keeps_value_in_force(conn: sqlite3.Connection, tmp_path: Path) -> None:
    _publish_two(conn, tmp_path)
    still_v1 = effective_as_of(conn, logical_key_hash=_key_hash(), t=T1, session=date(2026, 1, 20))
    assert still_v1.version_key == "vk-v1"

    switched = effective_as_of(
        conn, logical_key_hash=_key_hash(), t=T1 + timedelta(days=1), session=date(2026, 2, 5)
    )
    assert switched.version_key == "vk-v2"

    pending = known_not_effective_as_of(
        conn, logical_key_hash=_key_hash(), t=T1, session=date(2026, 1, 20)
    )
    assert [item.version_key for item in pending] == ["vk-v2"]


def test_version_frame_reads_the_selected_partition(
    conn: sqlite3.Connection, tmp_path: Path
) -> None:
    _publish_two(conn, tmp_path)
    old = effective_as_of(conn, logical_key_hash=_key_hash(), t=T0, session=date(2026, 1, 2))
    assert version_frame(tmp_path, conn, old)["instrument_id"].to_list() == ["ins_old"]

    new = effective_as_of(
        conn, logical_key_hash=_key_hash(), t=T1 + timedelta(days=1), session=date(2026, 2, 5)
    )
    assert version_frame(tmp_path, conn, new)["instrument_id"].to_list() == ["ins_new"]


def test_conflicting_versions_with_same_availability_are_ambiguous(
    conn: sqlite3.Connection, tmp_path: Path
) -> None:
    publish(
        conn,
        tmp_path,
        rows=_rows(instrument="ins_a", available=T0, effective_session=date(2026, 1, 2)),
        versions=[
            _version(available=T0, effective_session=date(2026, 1, 2), key="vk-a", payload="a" * 64)
        ],
        partition_key="a",
        published_at=T0,
    )
    publish(
        conn,
        tmp_path,
        rows=_rows(instrument="ins_b", available=T0, effective_session=date(2026, 1, 2)),
        versions=[
            _version(available=T0, effective_session=date(2026, 1, 2), key="vk-b", payload="b" * 64)
        ],
        partition_key="b",
        published_at=T0,
    )
    with pytest.raises(PitError) as exc_info:
        known_as_of(conn, logical_key_hash=_key_hash(), t=T0)
    assert exc_info.value.code == "AMBIGUOUS_VERSION"


def test_cancelled_version_is_not_effective(conn: sqlite3.Connection, tmp_path: Path) -> None:
    publish(
        conn,
        tmp_path,
        rows=_rows(instrument="ins_x", available=T0, effective_session=date(2026, 1, 2)),
        versions=[
            make_version(
                logical_key=LOGICAL,
                payload_sha256="c" * 64,
                available_at=T0,
                ingested_at=T0,
                effective_at=datetime(2026, 1, 5, 14, 30, tzinfo=UTC),
                effective_session=date(2026, 1, 2),
                record_status="CANCELLED",
                version_key="vk-cancelled",
            )
        ],
        partition_key="c",
        published_at=T0,
    )
    with pytest.raises(PitError) as exc_info:
        effective_as_of(conn, logical_key_hash=_key_hash(), t=T0, session=date(2026, 1, 20))
    assert exc_info.value.code == "NOT_EFFECTIVE"
    pending = known_not_effective_as_of(
        conn, logical_key_hash=_key_hash(), t=T0, session=date(2026, 1, 20)
    )
    assert [version.version_key for version in pending] == ["vk-cancelled"]


def test_visible_versions_filter_by_availability(conn: sqlite3.Connection, tmp_path: Path) -> None:
    _publish_two(conn, tmp_path)
    assert len(visible_versions(conn, dataset="corporate_actions", t=T0)) == 1
    assert len(visible_versions(conn, dataset="corporate_actions", t=T1)) == 2
    assert len(load_versions(conn, logical_key_hash=_key_hash())) == 2


def test_cancellation_directed_in_ledger_respects_history(
    conn: sqlite3.Connection, tmp_path: Path
) -> None:
    key_b = {"dataset": "corporate_actions", "instrument_id": "ins_2", "action": "SPLIT"}
    hash_b = logical_key_hash(key_b)
    publish(
        conn,
        tmp_path,
        rows=[
            *_rows(instrument="ins_old", available=T0, effective_session=date(2026, 1, 2)),
            action_row(
                instrument_id="ins_independent",
                effective_session=date(2026, 1, 2),
                effective_at=datetime(2026, 1, 5, 14, 30, tzinfo=UTC),
                available_at=T0,
                ingested_at=T0,
            ),
        ],
        versions=[
            make_version(
                logical_key=LOGICAL,
                payload_sha256="a" * 64,
                available_at=T0,
                ingested_at=T0,
                effective_at=datetime(2026, 1, 5, 14, 30, tzinfo=UTC),
                effective_session=date(2026, 1, 2),
                version_key="vk-v1",
            ),
            make_version(
                logical_key=key_b,
                payload_sha256="b" * 64,
                available_at=T0,
                ingested_at=T0,
                effective_at=datetime(2026, 1, 5, 14, 30, tzinfo=UTC),
                effective_session=date(2026, 1, 2),
                version_key="vk-independent",
            ),
        ],
        partition_key="p1",
        published_at=T0,
    )
    cancellation_at = T0 + timedelta(days=1)
    publish(
        conn,
        tmp_path,
        rows=[
            action_row(
                instrument_id="ins_old",
                effective_session=date(2026, 1, 2),
                effective_at=datetime(2026, 1, 5, 14, 30, tzinfo=UTC),
                available_at=cancellation_at,
                ingested_at=cancellation_at,
                record_status="CANCELLED",
            )
        ],
        versions=[
            make_version(
                logical_key=LOGICAL,
                payload_sha256="c" * 64,
                available_at=cancellation_at,
                ingested_at=cancellation_at,
                effective_at=datetime(2026, 1, 5, 14, 30, tzinfo=UTC),
                effective_session=date(2026, 1, 2),
                record_status="CANCELLED",
                version_key="vk-cancel",
                cancels_version_key="vk-v1",
            )
        ],
        partition_key="p2",
        published_at=cancellation_at,
    )

    earlier = T0 + timedelta(hours=2)
    assert (
        effective_as_of(
            conn, logical_key_hash=_key_hash(), t=earlier, session=date(2026, 1, 20)
        ).version_key
        == "vk-v1"
    )
    assert known_as_of(conn, logical_key_hash=_key_hash(), t=earlier).version_key == "vk-v1"

    with pytest.raises(PitError) as exc_info:
        effective_as_of(
            conn, logical_key_hash=_key_hash(), t=cancellation_at, session=date(2026, 1, 20)
        )
    assert exc_info.value.code == "NOT_EFFECTIVE"

    assert (
        effective_as_of(
            conn,
            logical_key_hash=hash_b,
            t=cancellation_at,
            session=date(2026, 1, 20),
        ).version_key
        == "vk-independent"
    )

    pending = {
        version.version_key
        for version in known_not_effective_as_of(
            conn, logical_key_hash=_key_hash(), t=cancellation_at, session=date(2026, 1, 20)
        )
    }
    assert pending == {"vk-v1", "vk-cancel"}


def test_opaque_revision_ids_do_not_drive_ordering(
    conn: sqlite3.Connection, tmp_path: Path
) -> None:
    publish(
        conn,
        tmp_path,
        rows=_rows(instrument="ins_b", available=T0, effective_session=date(2026, 1, 2)),
        versions=[
            make_version(
                logical_key=LOGICAL,
                payload_sha256="b" * 64,
                available_at=T0,
                ingested_at=T0,
                effective_at=datetime(2026, 1, 5, 14, 30, tzinfo=UTC),
                effective_session=date(2026, 1, 2),
                revision_id="rev-b",
                version_key="vk-rev-b",
            )
        ],
        partition_key="p1",
        published_at=T0,
    )
    publish(
        conn,
        tmp_path,
        rows=_rows(instrument="ins_a", available=T1, effective_session=date(2026, 1, 2)),
        versions=[
            make_version(
                logical_key=LOGICAL,
                payload_sha256="a" * 64,
                available_at=T1,
                ingested_at=T1,
                effective_at=datetime(2026, 1, 5, 14, 30, tzinfo=UTC),
                effective_session=date(2026, 1, 2),
                revision_id="rev-a",
                version_key="vk-rev-a",
            )
        ],
        partition_key="p2",
        published_at=T1,
    )
    assert known_as_of(conn, logical_key_hash=_key_hash(), t=T0).version_key == "vk-rev-b"
    assert known_as_of(conn, logical_key_hash=_key_hash(), t=T1).version_key == "vk-rev-a"
    assert (
        effective_as_of(
            conn, logical_key_hash=_key_hash(), t=T1, session=date(2026, 1, 20)
        ).version_key
        == "vk-rev-a"
    )
