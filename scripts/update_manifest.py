"""Regenera docs/MANIFEST.md com tamanho e SHA-256 dos arquivos entregues."""

from __future__ import annotations

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / "docs" / "MANIFEST.md"
EXCLUDED_TOP_LEVEL = {".venv", ".git", "data", "logs"}
EXCLUDED_ANYWHERE = {"__pycache__", ".mypy_cache", ".pytest_cache", ".ruff_cache", "generated"}
INCLUDED_SUFFIXES = {".md", ".py", ".toml", ".yaml", ".sql", ".csv", ".json", ".lock"}
INCLUDED_NAMES = {".gitignore", ".python-version", ".env.example"}


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def included(path: Path) -> bool:
    relative = path.relative_to(ROOT)
    if relative.parts[0] in EXCLUDED_TOP_LEVEL:
        return False
    if any(part in EXCLUDED_ANYWHERE for part in relative.parts):
        return False
    if path == TARGET:
        return False
    if path.name in INCLUDED_NAMES:
        return True
    return path.suffix in INCLUDED_SUFFIXES


def main() -> int:
    rows: list[tuple[str, int, str]] = []
    for path in sorted(ROOT.rglob("*")):
        if not path.is_file() or not included(path):
            continue
        rows.append((path.relative_to(ROOT).as_posix(), path.stat().st_size, sha256_file(path)))

    lines = [
        "# Manifesto de integridade — pacote V9",
        "",
        (
            "SHA-256 dos arquivos entregues; o próprio manifesto é excluído para evitar "
            "autorreferência. Regenerar com `python scripts/update_manifest.py` após qualquer "
            "alteração documental ou de código."
        ),
        "",
        "| Arquivo | Bytes | SHA-256 |",
        "|---|---:|---|",
    ]
    lines.extend(f"| `{name}` | {size} | `{digest}` |" for name, size, digest in rows)
    TARGET.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"OK {TARGET} rows={len(rows)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
