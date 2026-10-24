from __future__ import annotations

import socket
from datetime import datetime
from pathlib import Path

import pytest

from swingtrade.config import load_config
from swingtrade.storage.csv_io import write_table_csv
from swingtrade.storage.ledger import ExperimentRecord, append_experiment
from swingtrade.storage.sqlite import init_db
from tests.conftest import NetworkBlockedError

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_connect_is_blocked() -> None:
    sock = socket.socket()
    try:
        with pytest.raises(NetworkBlockedError):
            sock.connect(("127.0.0.1", 9))
    finally:
        sock.close()


def test_create_connection_is_blocked() -> None:
    with pytest.raises(NetworkBlockedError):
        socket.create_connection(("127.0.0.1", 9))


def test_getaddrinfo_is_blocked() -> None:
    with pytest.raises(NetworkBlockedError):
        socket.getaddrinfo("example.com", 80)


def test_full_m0_flow_makes_no_connection(tmp_path: Path, now: datetime) -> None:
    loaded = load_config(PROJECT_ROOT / "config.yaml")
    conn = init_db(tmp_path / "flow.db")
    try:
        append_experiment(
            conn,
            ExperimentRecord(
                run_id="flow-1",
                run_type="dev",
                timestamp=now,
                commit="abc",
                config_hash=loaded.semantic_hash,
                data_manifest_hash="NONE",
                hypothesis_hash="h1",
            ),
        )
        write_table_csv(conn, "experiments", tmp_path / "experiments.csv")
    finally:
        conn.close()


def test_local_listener_receives_no_connection(tmp_path: Path, now: datetime) -> None:
    listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    listener.bind(("127.0.0.1", 0))
    listener.listen(1)
    listener.settimeout(0.05)
    try:
        loaded = load_config(PROJECT_ROOT / "config.yaml")
        conn = init_db(tmp_path / "flow2.db")
        try:
            append_experiment(
                conn,
                ExperimentRecord(
                    run_id="flow-2",
                    run_type="dev",
                    timestamp=now,
                    commit="abc",
                    config_hash=loaded.semantic_hash,
                    data_manifest_hash="NONE",
                    hypothesis_hash="h1",
                ),
            )
            write_table_csv(conn, "experiments", tmp_path / "experiments.csv")
        finally:
            conn.close()
        with pytest.raises(TimeoutError):
            listener.accept()
    finally:
        listener.close()
