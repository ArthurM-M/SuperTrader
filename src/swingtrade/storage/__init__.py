"""Persistência canônica em SQLite (M0: campanhas, eventos e experiments)."""

from swingtrade.storage.sqlite import SCHEMA_VERSION, init_db, open_db

__all__ = ["SCHEMA_VERSION", "init_db", "open_db"]
