from __future__ import annotations

import sqlite3
from collections.abc import Mapping
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from swingtrade.data.pit import iso_utc, logical_key_hash
from swingtrade.storage.manifest import DatasetManifest, manifest_id_for, write_manifest
from swingtrade.storage.parquet import content_hash, frame_for, write_partition
from swingtrade.storage.publication import (
    LedgerVersion,
    PublicationPlan,
    commit_publication,
    current_head,
    prepare_publication,
)

SCHEMA_VERSION = 1


def make_version(
    *,
    logical_key: Mapping[str, Any],
    payload_sha256: str,
    available_at: datetime,
    ingested_at: datetime,
    effective_at: datetime | None = None,
    effective_session: date | None = None,
    source: str = "synthetic",
    source_record_id: str = "rec-1",
    source_version_id: str | None = None,
    revision_id: str | None = None,
    record_status: str = "ACTIVE",
    version_key: str | None = None,
    cancels_version_key: str | None = None,
) -> LedgerVersion:
    key_hash = logical_key_hash(logical_key)
    return LedgerVersion(
        version_key=version_key or f"vk-{key_hash[:10]}-{payload_sha256[:8]}",
        logical_key_hash=key_hash,
        dataset="corporate_actions",
        logical_key=logical_key,
        available_at=available_at,
        ingested_at=ingested_at,
        source=source,
        payload_sha256=payload_sha256,
        effective_at=effective_at,
        effective_session=effective_session,
        source_record_id=source_record_id,
        source_version_id=source_version_id,
        revision_id=revision_id,
        record_status=record_status,
        cancels_version_key=cancels_version_key,
    )


def action_row(
    *,
    instrument_id: str = "ins_1",
    action_type: str = "SPLIT",
    effective_session: date,
    effective_at: datetime,
    available_at: datetime,
    ingested_at: datetime,
    ratio: tuple[str, str] | None = ("2", "1"),
    cash: str | None = None,
    record_status: str = "ACTIVE",
) -> dict[str, Any]:
    return {
        "instrument_id": instrument_id,
        "action_type": action_type,
        "effective_session": effective_session,
        "effective_at": effective_at,
        "available_at": available_at,
        "ingested_at": ingested_at,
        "source": "synthetic",
        "source_record_id": "rec-1",
        "ratio_num": Decimal(ratio[0]) if ratio else None,
        "ratio_den": Decimal(ratio[1]) if ratio else None,
        "cash_per_share": Decimal(cash) if cash else None,
        "currency": "USD",
        "record_status": record_status,
    }


def publish(
    conn: sqlite3.Connection,
    root: Path,
    *,
    rows: list[dict[str, Any]],
    versions: list[LedgerVersion],
    partition_key: str,
    published_at: datetime,
    published_by: str = "tests",
    dataset: str = "corporate_actions",
) -> tuple[PublicationPlan, DatasetManifest]:
    frame = frame_for(dataset, rows)
    head = current_head(conn, dataset)
    parent = None if head is None else str(head["manifest_id"])
    digest = content_hash(
        dataset=dataset,
        schema_version=SCHEMA_VERSION,
        partition_key=partition_key,
        frame=frame,
    )
    manifest_id = manifest_id_for(
        dataset=dataset,
        schema_version=SCHEMA_VERSION,
        partition_key=partition_key,
        content_hash=digest,
        parent_manifest_id=parent,
        row_count=frame.height,
    )
    written = write_partition(
        root,
        dataset=dataset,
        schema_version=SCHEMA_VERSION,
        partition_key=partition_key,
        frame=frame,
    )
    manifest = DatasetManifest(
        dataset=dataset,
        schema_version=SCHEMA_VERSION,
        partition_key=partition_key,
        content_hash=digest,
        manifest_id=manifest_id,
        row_count=frame.height,
        file_name=written.path.name,
        file_sha256=written.file_sha256,
        columns=tuple(frame.schema),
        generated_at_utc=iso_utc(published_at),
        parent_manifest_id=parent,
        published_by=published_by,
        min_available_at=iso_utc(min(row["available_at"] for row in rows)),
        max_available_at=iso_utc(max(row["available_at"] for row in rows)),
    )
    write_manifest(root, manifest)
    plan = prepare_publication(
        conn,
        dataset=dataset,
        schema_version=SCHEMA_VERSION,
        manifest_id=manifest_id,
        content_hash=digest,
        row_count=frame.height,
        published_by=published_by,
        published_at=published_at,
        versions=versions,
    )
    commit_publication(conn, plan, versions)
    return plan, manifest
