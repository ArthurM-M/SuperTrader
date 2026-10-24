from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

from swingtrade.core.lock import InstanceLock, InstanceLockError

_CHILD = """
import sys
from swingtrade.core.lock import InstanceLock, InstanceLockError

lock = InstanceLock(sys.argv[1])
try:
    lock.acquire()
except InstanceLockError:
    raise SystemExit(7)
finally:
    lock.release()
raise SystemExit(0)
"""


def _run_child(path: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-c", _CHILD, str(path)],
        capture_output=True,
        text=True,
        timeout=15,
        check=False,
    )


def test_lock_creates_parent_directory(tmp_path: Path) -> None:
    path = tmp_path / "nested" / "engine.lock"
    with InstanceLock(path):
        assert path.is_file()


def test_second_instance_is_denied(tmp_path: Path) -> None:
    path = tmp_path / "engine.lock"
    first = InstanceLock(path)
    second = InstanceLock(path)
    first.acquire()
    try:
        with pytest.raises(InstanceLockError) as exc_info:
            second.acquire()
        assert exc_info.value.code == "LOCK_HELD"
    finally:
        first.release()
    second.acquire()
    second.release()


def test_release_allows_reacquire(tmp_path: Path) -> None:
    path = tmp_path / "engine.lock"
    lock = InstanceLock(path)
    lock.acquire()
    lock.release()
    lock.acquire()
    lock.release()
    assert not lock.held


def test_subprocess_is_denied_then_allowed(tmp_path: Path) -> None:
    path = tmp_path / "engine.lock"
    lock = InstanceLock(path)
    lock.acquire()
    try:
        blocked = _run_child(path)
        assert blocked.returncode == 7
    finally:
        lock.release()
    allowed = _run_child(path)
    assert allowed.returncode == 0


def test_lock_file_contains_pid(tmp_path: Path) -> None:
    path = tmp_path / "engine.lock"
    with InstanceLock(path):
        content = path.read_text(encoding="utf-8")
    assert f"pid={os.getpid()}" in content
    assert "utc=" in content


def test_release_without_acquire_is_noop(tmp_path: Path) -> None:
    InstanceLock(tmp_path / "engine.lock").release()
