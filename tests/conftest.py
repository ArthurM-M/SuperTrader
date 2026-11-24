from __future__ import annotations

import copy
import socket
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
import yaml

from swingtrade.status import MARKERS_BY_MODULE, SAFETY_MODULES
from swingtrade.storage.sqlite import init_db

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_ROOT / "config.yaml"


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Aplica markers de responsabilidade/milestone a partir da tabela única.

    A tabela vive em `swingtrade.status`, a mesma usada por
    `swingtrade verification-plan`, para não duplicar a categorização.
    """
    for item in items:
        module = item.module.__name__.rsplit(".", 1)[-1]
        for name in MARKERS_BY_MODULE.get(module, ()):
            item.add_marker(getattr(pytest.mark, name))
        if module in SAFETY_MODULES:
            item.add_marker(pytest.mark.safety)


class NetworkBlockedError(OSError):
    """Erro levantado quando um teste tenta abrir rede."""


def _blocked(*args: Any, **kwargs: Any) -> None:
    raise NetworkBlockedError("rede bloqueada nos testes")


@pytest.fixture(autouse=True)
def block_network(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Nenhum teste abre rede; o bloqueio é comprovado em test_network_guard."""
    monkeypatch.setattr(socket.socket, "connect", _blocked)
    monkeypatch.setattr(socket.socket, "connect_ex", _blocked)
    monkeypatch.setattr(socket, "create_connection", _blocked)
    monkeypatch.setattr(socket, "getaddrinfo", _blocked)
    yield


@pytest.fixture
def config_path() -> Path:
    return CONFIG_PATH


@pytest.fixture
def valid_mapping() -> dict[str, Any]:
    data = yaml.safe_load(CONFIG_PATH.read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    return copy.deepcopy(data)


@pytest.fixture
def write_config(tmp_path: Path):
    def _write(mapping: dict[str, Any], name: str = "config.yaml") -> Path:
        path = tmp_path / name
        path.write_text(
            yaml.safe_dump(mapping, sort_keys=False, allow_unicode=True),
            encoding="utf-8",
        )
        return path

    return _write


@pytest.fixture
def freeze_ref() -> str:
    return "freeze-test-2026-10-24"


@pytest.fixture
def now() -> datetime:
    return datetime(2026, 10, 24, 12, 0, tzinfo=UTC)


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "trade.db"


@pytest.fixture
def conn(db_path: Path):
    connection = init_db(db_path)
    try:
        yield connection
    finally:
        connection.close()


@pytest.fixture
def sentinel() -> str:
    return "S3NT1NEL_NAO_VAZAR_9f3a"
