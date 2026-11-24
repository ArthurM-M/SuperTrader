"""Manifestos de dataset: identidade, verificação e hash do conjunto (D-030).

O manifesto é o contrato entre o arquivo Parquet e o ledger. Ele é nomeado pelo
próprio `manifest_id`, que inclui o dataset — dois datasets nunca colidem por
nome — e é gravado de forma imutável (no-clobber).
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from uuid import uuid4

MANIFEST_DIRNAME = "_manifests"


class ManifestError(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True, slots=True)
class DatasetManifest:
    dataset: str
    schema_version: int
    partition_key: str
    content_hash: str
    manifest_id: str
    row_count: int
    file_name: str
    file_sha256: str
    columns: tuple[str, ...]
    generated_at_utc: str
    parent_manifest_id: str | None = None
    published_by: str = "unknown"
    min_effective_at: str | None = None
    max_effective_at: str | None = None
    min_available_at: str | None = None
    max_available_at: str | None = None

    def to_json(self) -> dict[str, Any]:
        return {
            "dataset": self.dataset,
            "schema_version": self.schema_version,
            "partition_key": self.partition_key,
            "content_hash": self.content_hash,
            "manifest_id": self.manifest_id,
            "row_count": self.row_count,
            "file_name": self.file_name,
            "file_sha256": self.file_sha256,
            "columns": list(self.columns),
            "generated_at_utc": self.generated_at_utc,
            "parent_manifest_id": self.parent_manifest_id,
            "published_by": self.published_by,
            "min_effective_at": self.min_effective_at,
            "max_effective_at": self.max_effective_at,
            "min_available_at": self.min_available_at,
            "max_available_at": self.max_available_at,
        }

    @classmethod
    def from_json(cls, payload: dict[str, Any]) -> DatasetManifest:
        columns = payload.get("columns")
        if not isinstance(columns, list):
            raise ManifestError("MANIFEST_INVALID", "colunas ausentes")
        try:
            parent = payload.get("parent_manifest_id")
            return cls(
                dataset=str(payload["dataset"]),
                schema_version=int(payload["schema_version"]),
                partition_key=str(payload["partition_key"]),
                content_hash=str(payload["content_hash"]),
                manifest_id=str(payload["manifest_id"]),
                row_count=int(payload["row_count"]),
                file_name=str(payload["file_name"]),
                file_sha256=str(payload["file_sha256"]),
                columns=tuple(str(name) for name in columns),
                generated_at_utc=str(payload["generated_at_utc"]),
                parent_manifest_id=None if parent in (None, "") else str(parent),
                published_by=str(payload.get("published_by", "unknown")),
                min_effective_at=payload.get("min_effective_at"),
                max_effective_at=payload.get("max_effective_at"),
                min_available_at=payload.get("min_available_at"),
                max_available_at=payload.get("max_available_at"),
            )
        except KeyError as exc:
            raise ManifestError("MANIFEST_INVALID", f"campo ausente: {exc}") from exc


def manifest_id_for(
    *,
    dataset: str,
    schema_version: int,
    partition_key: str,
    content_hash: str,
    parent_manifest_id: str | None,
    row_count: int,
) -> str:
    payload = {
        "dataset": dataset,
        "schema_version": schema_version,
        "partition_key": partition_key,
        "content_hash": content_hash,
        "parent_manifest_id": parent_manifest_id or "",
        "row_count": row_count,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def manifest_dir(root: Path, dataset: str) -> Path:
    return root / dataset / MANIFEST_DIRNAME


def manifest_path(root: Path, dataset: str, manifest_id: str) -> Path:
    return manifest_dir(root, dataset) / f"{manifest_id}.json"


def atomic_no_clobber(target: Path, payload: bytes) -> None:
    """Publica `payload` sem sobrescrever; `EEXIST` só aceita conteúdo idêntico."""
    target.parent.mkdir(parents=True, exist_ok=True)
    tmp = target.with_name(f".tmp-{os.getpid()}-{uuid4().hex}-{target.name}")
    fd = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o644)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(payload)
            handle.flush()
            os.fsync(handle.fileno())
        try:
            os.link(tmp, target)
        except FileExistsError:
            if target.read_bytes() != payload:
                raise ManifestError("MANIFEST_CONFLICT", "conteúdo existente diverge") from None
        fsync_dir(target.parent)
    finally:
        tmp.unlink(missing_ok=True)


def fsync_dir(path: Path) -> None:
    fd = os.open(path, os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def write_manifest(root: Path, manifest: DatasetManifest) -> Path:
    """Grava o manifesto de forma atômica e sem sobrescrita."""
    target = manifest_path(root, manifest.dataset, manifest.manifest_id)
    payload = (
        json.dumps(manifest.to_json(), indent=2, sort_keys=True, ensure_ascii=False) + "\n"
    ).encode("utf-8")
    atomic_no_clobber(target, payload)
    return target


def load_manifest(path: Path) -> DatasetManifest:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise ManifestError("MANIFEST_INVALID", "manifesto não é um objeto")
    return DatasetManifest.from_json(payload)


def dataset_set_hash(pairs: list[tuple[str, int, str]]) -> str:
    """`data_manifest_hash`: hash determinístico do conjunto de datasets."""
    canonical = json.dumps(sorted(pairs), separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()
