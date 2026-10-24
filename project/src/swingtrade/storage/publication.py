"""Publicação transacional de datasets (D-029/D-035).

Ordem: reserva durável de sequências (lacunas permitidas) → gravação dos
arquivos → commit atômico que insere `dataset_publications` **e**
`ingest_ledger`. O ledger referencia o manifesto, portanto nunca depende de
atualização posterior. Falhas deixam apenas lacunas de sequência e arquivos
órfãos que podem ser varridos com segurança.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

from swingtrade.data.pit import canonical_json, iso_utc
from swingtrade.storage.manifest import load_manifest, manifest_path
from swingtrade.storage.parquet import partition_dir
from swingtrade.storage.sqlite import transaction

VALID_STATUS = frozenset({"ACTIVE", "CANCELLED"})


class PublicationError(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True, slots=True)
class LedgerVersion:
    version_key: str
    logical_key_hash: str
    dataset: str
    logical_key: Mapping[str, Any]
    available_at: datetime
    ingested_at: datetime
    source: str
    payload_sha256: str
    effective_at: datetime | None = None
    effective_session: date | None = None
    source_record_id: str | None = None
    source_version_id: str | None = None
    revision_id: str | None = None
    record_status: str = "ACTIVE"
    cancelled_at: datetime | None = None
    cancels_version_key: str | None = None

    def validate(self) -> None:
        if self.record_status not in VALID_STATUS:
            raise PublicationError("RECORD_STATUS_INVALID", "record_status inválido")
        for moment, name in (
            (self.available_at, "available_at"),
            (self.ingested_at, "ingested_at"),
        ):
            if moment.tzinfo is None or moment.utcoffset() is None:
                raise PublicationError("NAIVE_TIMESTAMP", f"{name} deve ser aware")


@dataclass(frozen=True, slots=True)
class PublicationPlan:
    publication_id: int
    dataset: str
    schema_version: int
    manifest_id: str
    parent_manifest_id: str | None
    content_hash: str
    row_count: int
    published_at_utc: datetime
    published_by: str
    ingest_seqs: tuple[int, ...] = field(default_factory=tuple)


def _hash(payload: Mapping[str, Any]) -> str:
    return hashlib.sha256(canonical_json(payload).encode("utf-8")).hexdigest()


def reserve_sequence(conn: sqlite3.Connection, name: str) -> int:
    """Reserva durável; a lacuna permanece se a publicação falhar."""
    with transaction(conn):
        row = conn.execute("SELECT next_value FROM sequences WHERE name = ?", (name,)).fetchone()
        if row is None:
            raise PublicationError("SEQUENCE_UNKNOWN", f"sequência desconhecida: {name}")
        value = int(row[0])
        conn.execute("UPDATE sequences SET next_value = ? WHERE name = ?", (value + 1, name))
    return value


def current_head(conn: sqlite3.Connection, dataset: str) -> sqlite3.Row | None:
    row: sqlite3.Row | None = conn.execute(
        """
        SELECT * FROM dataset_publications AS p
        WHERE p.dataset = ?
          AND NOT EXISTS (
              SELECT 1 FROM dataset_publications AS c
              WHERE c.dataset = p.dataset AND c.parent_manifest_id = p.manifest_id
          )
        ORDER BY p.publication_id DESC
        LIMIT 1
        """,
        (dataset,),
    ).fetchone()
    return row


def validate_cancellation_targets(
    conn: sqlite3.Connection, versions: Sequence[LedgerVersion]
) -> None:
    """Valida referências de cancelamento antes de publicar (falha fechado)."""
    batch = {version.version_key: version.logical_key_hash for version in versions}
    for version in versions:
        target = version.cancels_version_key
        if not target:
            continue
        if version.record_status != "CANCELLED":
            raise PublicationError(
                "CANCEL_STATUS_INCONSISTENT",
                "apenas versões CANCELLED podem declarar cancels_version_key",
            )
        if target == version.version_key:
            raise PublicationError("CANCEL_TARGET_SELF", "versão não pode cancelar a si mesma")
        target_hash = batch.get(target)
        if target_hash is None:
            row = conn.execute(
                "SELECT logical_key_hash FROM ingest_ledger WHERE version_key = ?",
                (target,),
            ).fetchone()
            if row is None:
                raise PublicationError(
                    "CANCEL_TARGET_UNKNOWN", "cancelamento aponta para versão inexistente"
                )
            target_hash = str(row[0])
        if target_hash != version.logical_key_hash:
            raise PublicationError(
                "CANCEL_TARGET_MISMATCH", "cancelamento atravessa chaves lógicas distintas"
            )


def classify_versions(
    conn: sqlite3.Connection, versions: Sequence[LedgerVersion]
) -> tuple[LedgerVersion, ...]:
    """Separa versões novas de reimportações; conflito autoritativo falha."""
    for version in versions:
        version.validate()
    validate_cancellation_targets(conn, versions)
    fresh: list[LedgerVersion] = []
    for version in versions:
        version.validate()
        existing = conn.execute(
            "SELECT payload_sha256 FROM ingest_ledger WHERE version_key = ?",
            (version.version_key,),
        ).fetchone()
        if existing is not None:
            if str(existing[0]) != version.payload_sha256:
                raise PublicationError(
                    "SOURCE_VERSION_PAYLOAD_CONFLICT",
                    "mesma identidade de versão autoritativa com payload divergente",
                )
            continue
        latest = conn.execute(
            "SELECT available_at FROM ingest_ledger"
            " WHERE logical_key_hash = ? ORDER BY ingest_seq DESC LIMIT 1",
            (version.logical_key_hash,),
        ).fetchone()
        if latest is not None:
            previous = datetime.fromisoformat(str(latest[0]).replace("Z", "+00:00"))
            if version.available_at.astimezone(UTC) < previous.astimezone(UTC):
                raise PublicationError(
                    "AVAILABILITY_NONMONOTONIC",
                    "available_at anterior ao da versão já aceita para a mesma chave lógica",
                )
        fresh.append(version)
    return tuple(fresh)


def prepare_publication(
    conn: sqlite3.Connection,
    *,
    dataset: str,
    schema_version: int,
    manifest_id: str,
    content_hash: str,
    row_count: int,
    published_by: str,
    published_at: datetime,
    versions: Sequence[LedgerVersion],
) -> PublicationPlan:
    """Reserva sequências duráveis antes de qualquer gravação de arquivo."""
    if not versions:
        raise PublicationError(
            "EMPTY_PUBLICATION", "publicação exige ao menos uma versão de ledger"
        )
    validate_cancellation_targets(conn, versions)
    head = current_head(conn, dataset)
    parent = None if head is None else str(head["manifest_id"])
    publication_id = reserve_sequence(conn, "publication_id")
    ingest_seqs = tuple(reserve_sequence(conn, "ingest_seq") for _ in versions)
    return PublicationPlan(
        publication_id=publication_id,
        dataset=dataset,
        schema_version=schema_version,
        manifest_id=manifest_id,
        parent_manifest_id=parent,
        content_hash=content_hash,
        row_count=row_count,
        published_at_utc=published_at.astimezone(UTC),
        published_by=published_by,
        ingest_seqs=ingest_seqs,
    )


def _publication_hash(plan: PublicationPlan) -> str:
    return _hash(
        {
            "publication_id": plan.publication_id,
            "dataset": plan.dataset,
            "schema_version": plan.schema_version,
            "manifest_id": plan.manifest_id,
            "parent_manifest_id": plan.parent_manifest_id or "",
            "content_hash": plan.content_hash,
            "row_count": plan.row_count,
            "published_at_utc": iso_utc(plan.published_at_utc),
            "published_by": plan.published_by,
        }
    )


def _ledger_hash(version: LedgerVersion, ingest_seq: int, plan: PublicationPlan) -> str:
    return _hash(
        {
            "ingest_seq": ingest_seq,
            "version_key": version.version_key,
            "logical_key_hash": version.logical_key_hash,
            "dataset": version.dataset,
            "logical_key": dict(version.logical_key),
            "effective_at": iso_utc(version.effective_at) if version.effective_at else "",
            "effective_session": (
                version.effective_session.isoformat() if version.effective_session else ""
            ),
            "available_at": iso_utc(version.available_at),
            "ingested_at": iso_utc(version.ingested_at),
            "source": version.source,
            "source_record_id": version.source_record_id or "",
            "source_version_id": version.source_version_id or "",
            "revision_id": version.revision_id or "",
            "record_status": version.record_status,
            "cancelled_at": iso_utc(version.cancelled_at) if version.cancelled_at else "",
            "cancels_version_key": version.cancels_version_key or "",
            "parent_manifest_id": plan.parent_manifest_id or "",
            "manifest_id": plan.manifest_id,
            "payload_sha256": version.payload_sha256,
        }
    )


def commit_publication(
    conn: sqlite3.Connection,
    plan: PublicationPlan,
    versions: Sequence[LedgerVersion],
) -> None:
    """Publica manifesto e ledger no mesmo commit; nada parcial fica visível."""
    if len(versions) != len(plan.ingest_seqs):
        raise PublicationError("PUBLICATION_PLAN_MISMATCH", "sequências reservadas divergem")
    validate_cancellation_targets(conn, versions)
    try:
        with transaction(conn):
            head = current_head(conn, plan.dataset)
            head_id = None if head is None else str(head["manifest_id"])
            if head_id != plan.parent_manifest_id:
                raise PublicationError("MANIFEST_HEAD_CONFLICT", "manifesto-pai não é o head atual")
            conn.execute(
                """
                INSERT INTO dataset_publications (
                    publication_id, dataset, schema_version, manifest_id, parent_manifest_id,
                    content_hash, row_count, published_at_utc, published_by, record_hash
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    plan.publication_id,
                    plan.dataset,
                    plan.schema_version,
                    plan.manifest_id,
                    plan.parent_manifest_id,
                    plan.content_hash,
                    plan.row_count,
                    iso_utc(plan.published_at_utc),
                    plan.published_by,
                    _publication_hash(plan),
                ),
            )
            for ingest_seq, version in zip(plan.ingest_seqs, versions, strict=True):
                conn.execute(
                    """
                    INSERT INTO ingest_ledger (
                        ingest_seq, version_key, logical_key_hash, dataset, logical_key_json,
                        effective_at, effective_session, available_at, ingested_at, source,
                        source_record_id, source_version_id, revision_id, record_status,
                        cancelled_at, cancels_version_key, parent_manifest_id, manifest_id,
                        payload_sha256, record_hash
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        ingest_seq,
                        version.version_key,
                        version.logical_key_hash,
                        version.dataset,
                        canonical_json(dict(version.logical_key)),
                        iso_utc(version.effective_at) if version.effective_at else None,
                        (
                            version.effective_session.isoformat()
                            if version.effective_session
                            else None
                        ),
                        iso_utc(version.available_at),
                        iso_utc(version.ingested_at),
                        version.source,
                        version.source_record_id,
                        version.source_version_id,
                        version.revision_id,
                        version.record_status,
                        iso_utc(version.cancelled_at) if version.cancelled_at else None,
                        version.cancels_version_key,
                        plan.parent_manifest_id,
                        plan.manifest_id,
                        version.payload_sha256,
                        _ledger_hash(version, ingest_seq, plan),
                    ),
                )
    except sqlite3.IntegrityError as exc:
        message = str(exc)
        if "ux_dataset_publications_root" in message or "dataset_publications.dataset" in message:
            raise PublicationError("DATASET_FORK", "múltiplas raízes para o mesmo dataset") from exc
        if "ux_dataset_publications_child" in message:
            raise PublicationError("DATASET_FORK", "bifurcação da cadeia de manifestos") from exc
        if "dataset_publications.manifest_id" in message:
            raise PublicationError("MANIFEST_ALREADY_PUBLISHED", "manifesto já publicado") from exc
        raise PublicationError("PUBLICATION_INTEGRITY_ERROR", "violação de integridade") from exc


def dataset_manifest_hash(conn: sqlite3.Connection) -> str:
    """`data_manifest_hash` do conjunto de publicações correntes por dataset."""
    rows = conn.execute(
        """
        SELECT p.dataset, p.schema_version, p.content_hash
        FROM dataset_publications AS p
        WHERE NOT EXISTS (
            SELECT 1 FROM dataset_publications AS c
            WHERE c.dataset = p.dataset AND c.parent_manifest_id = p.manifest_id
        )
        ORDER BY p.dataset
        """
    ).fetchall()
    payload = [[str(row[0]), int(row[1]), str(row[2])] for row in rows]
    canonical = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def sweep_unreferenced(root: Path, conn: sqlite3.Connection) -> tuple[Path, ...]:
    """Remove arquivos não referenciados por publicações; nunca os referenciados."""
    keep_manifests: set[Path] = set()
    keep_files: set[Path] = set()
    rows = conn.execute("SELECT dataset, manifest_id FROM dataset_publications").fetchall()
    for dataset, manifest_id in ((str(r[0]), str(r[1])) for r in rows):
        path = manifest_path(root, dataset, manifest_id)
        if not path.is_file():
            raise PublicationError("MANIFEST_MISSING", "manifesto publicado ausente no disco")
        keep_manifests.add(path)
        manifest = load_manifest(path)
        keep_files.add(
            partition_dir(root, manifest.dataset, manifest.schema_version, manifest.partition_key)
            / manifest.file_name
        )

    removed: list[Path] = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        if path.name.startswith(".tmp-"):
            path.unlink()
            removed.append(path)
            continue
        if path.suffix == ".parquet" and path not in keep_files:
            path.unlink()
            removed.append(path)
            continue
        if (
            path.parent.name == "_manifests"
            and path.suffix == ".json"
            and path not in keep_manifests
        ):
            path.unlink()
            removed.append(path)
    return tuple(removed)
