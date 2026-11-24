"""Persistência Parquet write-once e verificação lógica (D-030).

Publicação atômica: grava em temporário, `fsync`, e publica com `os.link`, que
falha com `EEXIST` em vez de sobrescrever. Em `EEXIST` o arquivo existente é
comparado por integridade (hash registrado no manifesto) e por equivalência
lógica (schema, partição e conteúdo) — nunca por igualdade de bytes.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import uuid4

import polars as pl

from swingtrade.storage.manifest import fsync_dir


class ParquetError(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


_DATETIME = pl.Datetime("us", "UTC")

DATASET_SCHEMAS: dict[str, dict[str, pl.DataType]] = {
    "corporate_actions": {
        "instrument_id": pl.Utf8(),
        "action_type": pl.Utf8(),
        "effective_session": pl.Date(),
        "effective_at": _DATETIME,
        "available_at": _DATETIME,
        "ingested_at": _DATETIME,
        "source": pl.Utf8(),
        "source_record_id": pl.Utf8(),
        "ratio_num": pl.Decimal(38, 18),
        "ratio_den": pl.Decimal(38, 18),
        "cash_per_share": pl.Decimal(38, 6),
        "currency": pl.Utf8(),
        "record_status": pl.Utf8(),
    },
    "trading_calendar": {
        "session_date": pl.Date(),
        "open_at_utc": _DATETIME,
        "close_at_utc": _DATETIME,
        "early_close": pl.Boolean(),
        "source_version": pl.Utf8(),
    },
}


@dataclass(frozen=True, slots=True)
class WrittenPartition:
    dataset: str
    schema_version: int
    partition_key: str
    content_hash: str
    path: Path
    file_sha256: str
    row_count: int
    created: bool


def dataset_schema(dataset: str) -> dict[str, pl.DataType]:
    schema = DATASET_SCHEMAS.get(dataset)
    if schema is None:
        raise ParquetError("DATASET_UNKNOWN", f"dataset sem schema declarado: {dataset}")
    return schema


def frame_for(dataset: str, rows: list[dict[str, Any]]) -> pl.DataFrame:
    schema = dataset_schema(dataset)
    columns: dict[str, pl.Series] = {}
    for name, dtype in schema.items():
        values = [row.get(name) for row in rows]
        columns[name] = pl.Series(name, values, dtype=dtype)
    return pl.DataFrame(columns)


def validate_frame(frame: pl.DataFrame, dataset: str) -> None:
    expected = dataset_schema(dataset)
    actual = dict(frame.schema)
    if actual != expected:
        raise ParquetError("PARQUET_SCHEMA_MISMATCH", f"schema divergente em {dataset}")


def _canonical_value(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, datetime):
        moment = value.astimezone(UTC) if value.tzinfo is not None else value.replace(tzinfo=UTC)
        return moment.isoformat(timespec="microseconds")
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, Decimal):
        return format(value, "f")
    if isinstance(value, bool):
        return "true" if value else "false"
    return value


def canonical_rows(frame: pl.DataFrame) -> tuple[str, ...]:
    schema = dict(frame.schema)
    names = tuple(schema)
    normalized: list[str] = []
    for row in frame.iter_rows(named=True):
        payload = {name: _canonical_value(row[name]) for name in names}
        normalized.append(
            json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
        )
    return tuple(sorted(normalized))


def content_hash(
    *,
    dataset: str,
    schema_version: int,
    partition_key: str,
    frame: pl.DataFrame,
) -> str:
    rows = canonical_rows(frame)
    rows_digest = hashlib.sha256("\n".join(rows).encode("utf-8")).hexdigest()
    payload = {
        "dataset": dataset,
        "schema_version": schema_version,
        "partition_key": partition_key,
        "columns": list(frame.schema),
        "rows": rows_digest,
        "row_count": frame.height,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def partition_dir(root: Path, dataset: str, schema_version: int, partition_key: str) -> Path:
    return root / dataset / f"v{schema_version}" / partition_key


def read_partition(path: Path, dataset: str) -> pl.DataFrame:
    frame = pl.read_parquet(path)
    validate_frame(frame, dataset)
    return frame


def logical_equivalent(left: pl.DataFrame, right: pl.DataFrame) -> bool:
    if dict(left.schema) != dict(right.schema):
        return False
    if left.height != right.height:
        return False
    return canonical_rows(left) == canonical_rows(right)


def verify_partition(
    path: Path,
    *,
    dataset: str,
    schema_version: int,
    partition_key: str,
    expected_content_hash: str,
    expected_file_sha256: str | None = None,
) -> pl.DataFrame:
    """Verifica integridade registrada e equivalência lógica do arquivo existente."""
    if not path.is_file():
        raise ParquetError("PARTITION_MISSING", "partição inexistente")
    if expected_file_sha256 is not None and file_sha256(path) != expected_file_sha256:
        raise ParquetError("PARTITION_CORRUPT", "hash do arquivo diverge do manifesto")
    frame = read_partition(path, dataset)
    recorded = content_hash(
        dataset=dataset,
        schema_version=schema_version,
        partition_key=partition_key,
        frame=frame,
    )
    if recorded != expected_content_hash:
        raise ParquetError("PARTITION_CONFLICT", "conteúdo lógico diverge do endereço")
    return frame


def write_partition(
    root: Path,
    *,
    dataset: str,
    schema_version: int,
    partition_key: str,
    frame: pl.DataFrame,
    expected_file_sha256: str | None = None,
) -> WrittenPartition:
    """Publica uma partição imutável; nunca sobrescreve."""
    validate_frame(frame, dataset)
    digest = content_hash(
        dataset=dataset,
        schema_version=schema_version,
        partition_key=partition_key,
        frame=frame,
    )
    directory = partition_dir(root, dataset, schema_version, partition_key)
    directory.mkdir(parents=True, exist_ok=True)
    final = directory / f"{digest}.parquet"

    if final.exists():
        verify_partition(
            final,
            dataset=dataset,
            schema_version=schema_version,
            partition_key=partition_key,
            expected_content_hash=digest,
            expected_file_sha256=expected_file_sha256,
        )
        return WrittenPartition(
            dataset=dataset,
            schema_version=schema_version,
            partition_key=partition_key,
            content_hash=digest,
            path=final,
            file_sha256=file_sha256(final),
            row_count=frame.height,
            created=False,
        )

    tmp = directory / f".tmp-{os.getpid()}-{uuid4().hex}-{digest}.parquet"
    created = True
    try:
        frame.write_parquet(tmp)
        with tmp.open("rb+") as handle:
            os.fsync(handle.fileno())
        try:
            os.link(tmp, final)
        except FileExistsError:
            created = False
            verify_partition(
                final,
                dataset=dataset,
                schema_version=schema_version,
                partition_key=partition_key,
                expected_content_hash=digest,
                expected_file_sha256=expected_file_sha256,
            )
        except OSError as exc:  # filesystem sem hard link: falha fechada
            raise ParquetError("ATOMIC_WRITE_UNSUPPORTED", "hard link indisponível") from exc
        fsync_dir(directory)
    finally:
        tmp.unlink(missing_ok=True)

    return WrittenPartition(
        dataset=dataset,
        schema_version=schema_version,
        partition_key=partition_key,
        content_hash=digest,
        path=final,
        file_sha256=file_sha256(final),
        row_count=frame.height,
        created=created,
    )
