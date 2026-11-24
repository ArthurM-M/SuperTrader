"""Lock de instância única via flock (POSIX)."""

from __future__ import annotations

import fcntl
import os
import socket
from pathlib import Path
from typing import Self

from swingtrade.core.time import to_iso_utc, utc_now


class InstanceLockError(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


class InstanceLock:
    """Lock não bloqueante; a segunda instância recebe erro explícito."""

    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self._fd: int | None = None

    @property
    def held(self) -> bool:
        return self._fd is not None

    def acquire(self) -> None:
        if self._fd is not None:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            fd = os.open(self.path, os.O_CREAT | os.O_RDWR, 0o600)
        except OSError as exc:
            raise InstanceLockError("LOCK_OPEN_FAILED", "não foi possível abrir o lock") from exc

        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            os.close(fd)
            raise InstanceLockError("LOCK_HELD", "outra instância já possui o lock") from exc
        except OSError as exc:
            os.close(fd)
            raise InstanceLockError("LOCK_FAILED", "falha ao adquirir o lock") from exc

        metadata = (
            f"pid={os.getpid()} host={socket.gethostname()} utc={to_iso_utc(utc_now())}\n"
        ).encode()
        os.ftruncate(fd, 0)
        os.write(fd, metadata)
        os.fsync(fd)
        self._fd = fd

    def release(self) -> None:
        if self._fd is None:
            return
        fd = self._fd
        self._fd = None
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)

    def __enter__(self) -> Self:
        self.acquire()
        return self

    def __exit__(self, exc_type: object, exc: object, traceback: object) -> None:
        self.release()
