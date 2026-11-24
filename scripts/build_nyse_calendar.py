"""Gera o artefato congelado do calendário NYSE (D-028).

Ferramenta de build, nunca importada pelo runtime. Usa
`pandas_market_calendars` apenas como oráculo de geração; o pacote consome o
CSV gerado e não depende de pandas.

Uso: python scripts/build_nyse_calendar.py [--out DIR]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import platform
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pandas as pd
import pandas_market_calendars as mcal

START = "2015-01-01"
END = "2030-12-31"
EXCHANGE_TZ = "America/New_York"

# Candidatos documentados de fechamento extraordinário dentro do horizonte.
# O script verifica no oráculo se a data está realmente fechada; não inventa.
EXTRAORDINARY_CLOSURES: tuple[tuple[str, str], ...] = (
    ("2018-12-05", "National day of mourning - George H. W. Bush"),
    ("2025-01-09", "National day of mourning - Jimmy Carter"),
)

OUTPUT_DIR = Path(__file__).resolve().parents[1] / "src" / "swingtrade" / "data" / "reference"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _exchange_version() -> str:
    try:
        import exchange_calendars

        return str(exchange_calendars.__version__)
    except Exception:  # pragma: no cover - build tool only
        return "unknown"


def _pandas_market_calendars_version() -> str:
    return str(mcal.__version__)


def build_rows() -> tuple[list[dict[str, str]], list[dict[str, str]]]:
    calendar = mcal.get_calendar("NYSE")
    schedule = calendar.schedule(start_date=START, end_date=END)

    sessions: list[dict[str, str]] = []
    knowledge: list[dict[str, str]] = []
    observed_at = datetime.now(tz=UTC).isoformat(timespec="microseconds").replace("+00:00", "Z")

    for index, row in schedule.iterrows():
        open_et = row["market_open"].tz_convert(EXCHANGE_TZ)
        close_et = row["market_close"].tz_convert(EXCHANGE_TZ)
        session_date = index.strftime("%Y-%m-%d")
        early_close = close_et.strftime("%H:%M") != "16:00"
        sessions.append(
            {
                "session_date": session_date,
                "open_et": open_et.strftime("%H:%M"),
                "close_et": close_et.strftime("%H:%M"),
                "early_close": "true" if early_close else "false",
            }
        )
        if early_close:
            knowledge.append(
                {
                    "fact_id": f"EARLY_CLOSE:{session_date}",
                    "session_date": session_date,
                    "fact_type": "EARLY_CLOSE",
                    "announced_at": "",
                    "availability_evidence": "LIBRARY_DATA",
                    "snapshot_observed_at": observed_at,
                    "ref_url": "",
                    "source_ref": f"exchange_calendars@{_exchange_version()}",
                    "notes": (
                        "Early close derivado do fechamento 13:00 ET do oráculo; "
                        "sem URL primária coletada."
                    ),
                }
            )

    session_dates = {row["session_date"] for row in sessions}
    for session_date, note in EXTRAORDINARY_CLOSURES:
        if session_date in session_dates:
            continue
        knowledge.append(
            {
                "fact_id": f"CLOSED_EXTRAORDINARY:{session_date}",
                "session_date": session_date,
                "fact_type": "CLOSED_EXTRAORDINARY",
                "announced_at": "",
                "availability_evidence": "LIBRARY_DATA",
                "snapshot_observed_at": observed_at,
                "ref_url": "",
                "source_ref": f"exchange_calendars@{_exchange_version()}",
                "notes": note,
            }
        )

    return sessions, knowledge


def _write_csv(path: Path, rows: list[dict[str, str]], fieldnames: list[str]) -> None:
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def build_meta(
    sessions: list[dict[str, str]],
    knowledge: list[dict[str, str]],
    schedule_path: Path,
    knowledge_path: Path,
) -> dict[str, Any]:
    return {
        "artifact": "nyse_schedule",
        "horizon": {"start": START, "end": END},
        "exchange": "NYSE",
        "timezone": EXCHANGE_TZ,
        "generated_at": knowledge[0]["snapshot_observed_at"] if knowledge else "",
        "generator": {
            "script": "scripts/build_nyse_calendar.py",
            "pandas_market_calendars": _pandas_market_calendars_version(),
            "exchange_calendars": _exchange_version(),
            "pandas": pd.__version__,
            "python": platform.python_version(),
        },
        "counts": {
            "sessions": len(sessions),
            "early_closes": sum(1 for row in sessions if row["early_close"] == "true"),
            "knowledge_facts": len(knowledge),
        },
        "files": {
            "nyse_schedule.csv": {
                "bytes": schedule_path.stat().st_size,
                "sha256": sha256_file(schedule_path),
            },
            "nyse_calendar_knowledge.csv": {
                "bytes": knowledge_path.stat().st_size,
                "sha256": sha256_file(knowledge_path),
            },
        },
        "references": [
            {
                "kind": "ORACLE_LIBRARY",
                "name": "pandas_market_calendars",
                "version": _pandas_market_calendars_version(),
                "role": "generator",
                "independence": "NOT_INDEPENDENT",
            },
            {
                "kind": "OFFICIAL_CALENDAR",
                "name": "NYSE holidays and trading hours",
                "url": "https://www.nyse.com/markets/hours-calendars",
                "role": "reference_crosscheck",
                "status": "NOT_FETCHED",
                "limitation": (
                    "Cross-check oficial pendente; nao registrar como validacao independente."
                ),
            },
        ],
        "limitations": [
            "Paridade com o gerador e consistencia, nao validacao independente.",
            "Fechamentos extraordinarios tem evidencia LIBRARY_DATA, sem URL primaria coletada.",
            "Early closes nao possuem announced_at primario; available_at usa o snapshot.",
            "Horizonte verificado 2015-01-01..2030-12-31; fora dele o runtime falha fechado.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Gera calendario NYSE congelado")
    parser.add_argument("--out", default=str(OUTPUT_DIR))
    args = parser.parse_args()
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    sessions, knowledge = build_rows()

    schedule_path = out_dir / "nyse_schedule.csv"
    knowledge_path = out_dir / "nyse_calendar_knowledge.csv"
    _write_csv(schedule_path, sessions, ["session_date", "open_et", "close_et", "early_close"])
    _write_csv(
        knowledge_path,
        knowledge,
        [
            "fact_id",
            "session_date",
            "fact_type",
            "announced_at",
            "availability_evidence",
            "snapshot_observed_at",
            "ref_url",
            "source_ref",
            "notes",
        ],
    )

    meta = build_meta(sessions, knowledge, schedule_path, knowledge_path)
    meta_path = out_dir / "CALENDAR_META.json"
    meta_path.write_text(
        json.dumps(meta, indent=2, sort_keys=True, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(json.dumps({"status": "OK", "meta": str(meta_path), **meta["counts"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
