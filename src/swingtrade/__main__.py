"""Permite `python -m swingtrade` sem console script instalado."""

from __future__ import annotations

from swingtrade.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
