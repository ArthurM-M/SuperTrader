from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime
from pathlib import Path

import polars as pl
import pytest

from swingtrade.storage.parquet import (
    ParquetError,
    WrittenPartition,
    content_hash,
    file_sha256,
    frame_for,
    partition_dir,
    read_partition,
    write_partition,
)
from tests.m1_helpers import action_row

NOW = datetime(2026, 1, 5, 12, 0, tzinfo=UTC)


def _rows() -> list[dict[str, object]]:
    return [
        action_row(
            effective_session=date(2026, 1, 5),
            effective_at=NOW,
            available_at=NOW,
            ingested_at=NOW,
        )
    ]


def _write(root: Path, rows: list[dict[str, object]], key: str = "2026") -> WrittenPartition:
    frame = frame_for("corporate_actions", rows)  # type: ignore[arg-type]
    return write_partition(
        root, dataset="corporate_actions", schema_version=1, partition_key=key, frame=frame
    )


def test_roundtrip_preserves_types(tmp_path: Path) -> None:
    written = _write(tmp_path, _rows())
    frame = read_partition(written.path, "corporate_actions")  # type: ignore[attr-defined]
    assert frame.height == 1
    row = frame.to_dicts()[0]
    assert row["effective_session"] == date(2026, 1, 5)
    assert row["ratio_num"] == 2
    assert frame.schema["available_at"] == pl.Datetime("us", "UTC")


def test_same_logical_content_is_idempotent_regardless_of_row_order(tmp_path: Path) -> None:
    first_row = action_row(
        instrument_id="ins_1",
        effective_session=date(2026, 1, 5),
        effective_at=NOW,
        available_at=NOW,
        ingested_at=NOW,
    )
    second_row = action_row(
        instrument_id="ins_2",
        effective_session=date(2026, 1, 6),
        effective_at=NOW,
        available_at=NOW,
        ingested_at=NOW,
    )
    first = _write(tmp_path, [first_row, second_row])
    second = _write(tmp_path, [second_row, first_row])
    assert first.content_hash == second.content_hash  # type: ignore[attr-defined]
    assert first.created is True  # type: ignore[attr-defined]
    assert second.created is False  # type: ignore[attr-defined]


def test_content_hash_changes_with_value(tmp_path: Path) -> None:
    left = _write(tmp_path, _rows())
    changed = _rows()
    changed[0]["action_type"] = "CASH_DIVIDEND"
    changed[0]["cash_per_share"] = None
    right = _write(tmp_path, changed)
    assert left.content_hash != right.content_hash  # type: ignore[attr-defined]


def test_schema_mismatch_is_rejected(tmp_path: Path) -> None:
    frame = frame_for("corporate_actions", _rows())  # type: ignore[arg-type]
    broken = frame.drop("currency")
    with pytest.raises(ParquetError) as exc_info:
        write_partition(
            tmp_path,
            dataset="corporate_actions",
            schema_version=1,
            partition_key="2026",
            frame=broken,
        )
    assert exc_info.value.code == "PARQUET_SCHEMA_MISMATCH"


def test_conflicting_content_at_same_address_is_rejected(tmp_path: Path) -> None:
    written = _write(tmp_path, _rows())
    digest = written.content_hash  # type: ignore[attr-defined]
    target = partition_dir(tmp_path, "corporate_actions", 1, "2026") / f"{digest}.parquet"
    frame = frame_for("corporate_actions", _rows())  # type: ignore[arg-type]
    other = frame.with_columns(pl.lit("XYZ").alias("instrument_id"))
    other.write_parquet(target)

    with pytest.raises(ParquetError) as exc_info:
        _write(tmp_path, _rows())
    assert exc_info.value.code == "PARTITION_CONFLICT"


def test_corrupted_file_fails_integrity_check(tmp_path: Path) -> None:
    written = _write(tmp_path, _rows())
    recorded = written.file_sha256  # type: ignore[attr-defined]
    with written.path.open("ab") as handle:  # type: ignore[attr-defined]
        handle.write(b"corruption")

    with pytest.raises(ParquetError) as exc_info:
        write_partition(
            tmp_path,
            dataset="corporate_actions",
            schema_version=1,
            partition_key="2026",
            frame=frame_for("corporate_actions", _rows()),  # type: ignore[arg-type]
            expected_file_sha256=recorded,
        )
    assert exc_info.value.code == "PARTITION_CORRUPT"


def test_no_overwrite_and_single_file_under_concurrency(tmp_path: Path) -> None:
    frame = frame_for("corporate_actions", _rows())  # type: ignore[arg-type]

    def write_once() -> bool:
        return write_partition(
            tmp_path,
            dataset="corporate_actions",
            schema_version=1,
            partition_key="2026",
            frame=frame,
        ).created

    with ThreadPoolExecutor(max_workers=4) as pool:
        created = list(pool.map(lambda _: write_once(), range(4)))
    assert created.count(True) == 1
    files = list(partition_dir(tmp_path, "corporate_actions", 1, "2026").glob("*.parquet"))
    assert len(files) == 1
    assert file_sha256(files[0]) == file_sha256(files[0])


def test_content_hash_is_sensitive_to_partition(tmp_path: Path) -> None:
    frame = frame_for("corporate_actions", _rows())  # type: ignore[arg-type]
    left = content_hash(
        dataset="corporate_actions", schema_version=1, partition_key="2026", frame=frame
    )
    right = content_hash(
        dataset="corporate_actions", schema_version=1, partition_key="2027", frame=frame
    )
    assert left != right
    assert not list(tmp_path.rglob(".tmp-*"))


MULTI_PROCESS_CODE = (
    "import sys\n"
    "from datetime import UTC, date, datetime\n"
    "from decimal import Decimal\n"
    "from pathlib import Path\n"
    "from swingtrade.storage.parquet import frame_for, write_partition\n"
    "root = Path(sys.argv[1])\n"
    "now = datetime(2026, 1, 5, 12, tzinfo=UTC)\n"
    "row = {\n"
    "    'instrument_id': 'ins_1', 'action_type': 'SPLIT',\n"
    "    'effective_session': date(2026, 1, 5), 'effective_at': now,\n"
    "    'available_at': now, 'ingested_at': now, 'source': 'synthetic',\n"
    "    'source_record_id': 'r1', 'ratio_num': Decimal('2'), 'ratio_den': Decimal('1'),\n"
    "    'cash_per_share': None, 'currency': 'USD', 'record_status': 'ACTIVE',\n"
    "}\n"
    "frame = frame_for('corporate_actions', [row])\n"
    "written = write_partition(root, dataset='corporate_actions', schema_version=1,"
    " partition_key='2026', frame=frame)\n"
    "print('CREATED' if written.created else 'EXISTING')\n"
)


def test_concurrent_publishers_in_separate_processes(tmp_path: Path) -> None:
    import subprocess
    import sys

    project_root = Path(__file__).resolve().parents[1]
    processes = [
        subprocess.Popen(
            [sys.executable, "-c", MULTI_PROCESS_CODE, str(tmp_path)],
            cwd=project_root,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        for _ in range(4)
    ]
    outputs: list[str] = []
    for process in processes:
        stdout, stderr = process.communicate(timeout=120)
        assert process.returncode == 0, stderr
        outputs.append(stdout.strip())

    assert outputs.count("CREATED") == 1
    assert outputs.count("EXISTING") == 3
    files = list(partition_dir(tmp_path, "corporate_actions", 1, "2026").glob("*.parquet"))
    assert len(files) == 1
    assert not list(tmp_path.rglob(".tmp-*"))
