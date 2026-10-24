"""Consultas `as_of` sobre o ledger de ingestão e as partições Parquet.

O SQLite guarda o índice point-in-time (ordem de ingestão, disponibilidade,
efetividade e status); o Parquet guarda a série. A consulta resolve primeiro o
vencedor no ledger e só então lê o arquivo do manifesto correspondente.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path

import polars as pl

from swingtrade.data.pit import (
    PitError,
    PitVersion,
    RecordStatus,
    ensure_utc,
    select_effective,
    select_known,
    select_known_not_effective,
)
from swingtrade.storage.manifest import load_manifest, manifest_path
from swingtrade.storage.parquet import partition_dir, read_partition
from swingtrade.storage.sqlite import transaction  # noqa: F401  (reexport estável)


@dataclass(frozen=True, slots=True)
class StoredVersion:
    ingest_seq: int
    version_key: str
    logical_key_hash: str
    dataset: str
    available_at: datetime
    ingested_at: datetime
    manifest_id: str
    parent_manifest_id: str | None
    effective_at: datetime | None
    effective_session: date | None
    status: RecordStatus
    cancels_version_key: str | None = None

    def pit(self) -> PitVersion:
        return PitVersion(
            version_key=self.version_key,
            logical_key_hash=self.logical_key_hash,
            available_at=self.available_at,
            effective_at=self.effective_at,
            effective_session=self.effective_session,
            status=self.status,
            cancels_version_key=self.cancels_version_key,
        )


def _parse(value: object) -> datetime | None:
    if value is None:
        return None
    return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(UTC)


def _parse_date(value: object) -> date | None:
    return None if value is None else date.fromisoformat(str(value))


def _row_to_version(row: sqlite3.Row) -> StoredVersion:
    available = _parse(row["available_at"])
    ingested = _parse(row["ingested_at"])
    assert available is not None and ingested is not None
    return StoredVersion(
        ingest_seq=int(row["ingest_seq"]),
        version_key=str(row["version_key"]),
        logical_key_hash=str(row["logical_key_hash"]),
        dataset=str(row["dataset"]),
        available_at=available,
        ingested_at=ingested,
        manifest_id=str(row["manifest_id"]),
        parent_manifest_id=(
            None if row["parent_manifest_id"] is None else str(row["parent_manifest_id"])
        ),
        effective_at=_parse(row["effective_at"]),
        effective_session=_parse_date(row["effective_session"]),
        status=RecordStatus(str(row["record_status"])),
        cancels_version_key=(
            None if row["cancels_version_key"] is None else str(row["cancels_version_key"])
        ),
    )


def load_versions(
    conn: sqlite3.Connection,
    *,
    logical_key_hash: str,
) -> tuple[StoredVersion, ...]:
    rows = conn.execute(
        "SELECT * FROM ingest_ledger WHERE logical_key_hash = ? ORDER BY ingest_seq",
        (logical_key_hash,),
    ).fetchall()
    return tuple(_row_to_version(row) for row in rows)


def _visible(versions: tuple[StoredVersion, ...], t: datetime) -> tuple[StoredVersion, ...]:
    moment = ensure_utc(t, field="t")
    return tuple(v for v in versions if v.available_at <= moment)


def _by_key(versions: tuple[StoredVersion, ...], version_key: str) -> StoredVersion:
    for version in versions:
        if version.version_key == version_key:
            return version
    raise PitError("VERSION_NOT_FOUND", "versão selecionada não encontrada no ledger")


def known_as_of(conn: sqlite3.Connection, *, logical_key_hash: str, t: datetime) -> StoredVersion:
    versions = load_versions(conn, logical_key_hash=logical_key_hash)
    chosen = select_known((v.pit() for v in versions), t)
    return _by_key(versions, chosen.version_key)


def effective_as_of(
    conn: sqlite3.Connection,
    *,
    logical_key_hash: str,
    t: datetime,
    session: date | None = None,
) -> StoredVersion:
    versions = load_versions(conn, logical_key_hash=logical_key_hash)
    chosen = select_effective((v.pit() for v in versions), t, session=session)
    return _by_key(versions, chosen.version_key)


def known_not_effective_as_of(
    conn: sqlite3.Connection,
    *,
    logical_key_hash: str,
    t: datetime,
    session: date | None = None,
) -> tuple[StoredVersion, ...]:
    versions = load_versions(conn, logical_key_hash=logical_key_hash)
    pending = select_known_not_effective((v.pit() for v in versions), t, session=session)
    keys = {v.version_key for v in pending}
    return tuple(v for v in versions if v.version_key in keys)


def version_frame(root: Path, conn: sqlite3.Connection, version: StoredVersion) -> pl.DataFrame:
    row = conn.execute(
        "SELECT schema_version FROM dataset_publications WHERE manifest_id = ?",
        (version.manifest_id,),
    ).fetchone()
    if row is None:
        raise PitError("MANIFEST_NOT_FOUND", "manifesto da versão não publicado")
    schema_version = int(row[0])
    manifest_file = manifest_path(root, version.dataset, version.manifest_id)
    if not manifest_file.is_file():
        raise PitError("MANIFEST_NOT_FOUND", "arquivo de manifesto ausente")
    manifest = load_manifest(manifest_file)
    if manifest.dataset != version.dataset:
        raise PitError("MANIFEST_DATASET_MISMATCH", "manifesto de outro dataset")
    partition = (
        partition_dir(root, manifest.dataset, schema_version, manifest.partition_key)
        / manifest.file_name
    )
    return read_partition(partition, version.dataset)


def visible_versions(
    conn: sqlite3.Connection, *, dataset: str, t: datetime
) -> tuple[StoredVersion, ...]:
    moment = ensure_utc(t, field="t")
    rows = conn.execute(
        "SELECT * FROM ingest_ledger WHERE dataset = ? AND available_at <= ? ORDER BY ingest_seq",
        (dataset, moment.isoformat(timespec="microseconds")),
    ).fetchall()
    return tuple(_row_to_version(row) for row in rows)
