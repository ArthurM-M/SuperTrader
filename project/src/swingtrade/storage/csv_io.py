"""CSV determinístico com escape inequívoco de NULL (`\\N`).

Contrato canônico:
- NULL: token não citado `\\N`;
- strings: sempre citadas, com `\\` duplicado e `"` duplicado;
- literal `\\N`: escrito como `"\\\\N"`, jamais confundido com NULL;
- números/booleanos: não citados;
- floats finitos: `repr` round-trip; não finitos são erro;
- ordem fixa por chave primária, LF e UTF-8 sem BOM.
"""

from __future__ import annotations

import csv
import math
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

NULL_TOKEN = r"\N"

ColumnKind = Literal["str", "int", "float", "bool"]


class CsvContractError(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True, slots=True)
class Column:
    name: str
    kind: ColumnKind
    nullable: bool = False


TABLE_SPECS: dict[str, tuple[Column, ...]] = {
    "campaigns": (
        Column("campaign_id", "str"),
        Column("label", "str"),
        Column("mode", "str"),
        Column("registered_at_utc", "str"),
        Column("config_hash", "str"),
        Column("commit_sha", "str"),
        Column("strategy_orders_enabled", "bool"),
        Column("approval_ref", "str", nullable=True),
        Column("notes", "str", nullable=True),
    ),
    "events": (
        Column("event_id", "str"),
        Column("timestamp_utc", "str"),
        Column("event_type", "str"),
        Column("severity", "str"),
        Column("run_id", "str", nullable=True),
        Column("campaign_id", "str", nullable=True),
        Column("payload_json", "str"),
        Column("record_hash", "str"),
    ),
    "experiments": (
        Column("run_id", "str"),
        Column("run_type", "str"),
        Column("timestamp", "str"),
        Column("commit", "str"),
        Column("config_hash", "str"),
        Column("data_manifest_hash", "str"),
        Column("hypothesis_hash", "str"),
        Column("trial_class", "str"),
        Column("fidelity", "str"),
        Column("data_quality", "str"),
        Column("oos_inspected", "bool"),
        Column("daily_returns_hash", "str", nullable=True),
        Column("sharpe_daily", "float", nullable=True),
        Column("n_trades", "int", nullable=True),
        Column("notes", "str", nullable=True),
    ),
}


def _escape_string(value: str) -> str:
    return '"' + value.replace("\\", "\\\\").replace('"', '""') + '"'


def _format_field(value: Any, column: Column) -> str:
    if value is None:
        if not column.nullable:
            raise CsvContractError(
                "CSV_UNEXPECTED_NULL",
                f"NULL em coluna obrigatória: {column.name}",
            )
        return NULL_TOKEN
    if column.kind == "bool":
        return "1" if bool(value) else "0"
    if column.kind == "int":
        return str(int(value))
    if column.kind == "float":
        number = float(value)
        if not math.isfinite(number):
            raise CsvContractError("CSV_NON_FINITE_FLOAT", f"float não finito: {column.name}")
        return repr(number)
    return _escape_string(str(value))


def write_table_csv(conn: sqlite3.Connection, table: str, path: str | Path) -> Path:
    if table not in TABLE_SPECS:
        raise CsvContractError("CSV_TABLE_UNKNOWN", "tabela sem contrato CSV")
    columns = TABLE_SPECS[table]
    names = [column.name for column in columns]
    sql_names = ", ".join(f'"{name}"' for name in names)
    query = f'SELECT {sql_names} FROM "{table}" ORDER BY "{names[0]}"'
    rows = conn.execute(query).fetchall()

    lines = [",".join(names)]
    for row in rows:
        fields = [
            _format_field(row[name], column) for name, column in zip(names, columns, strict=True)
        ]
        lines.append(",".join(fields))

    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="")
    return output


def _parse_field(raw: str, column: Column) -> Any:
    if raw == NULL_TOKEN:
        if not column.nullable:
            raise CsvContractError("CSV_UNEXPECTED_NULL", f"NULL inesperado: {column.name}")
        return None
    if column.kind == "str":
        return raw.replace("\\\\", "\\")
    if column.kind == "bool":
        if raw not in {"0", "1"}:
            raise CsvContractError("CSV_BOOL_INVALID", f"booleano inválido: {column.name}")
        return raw == "1"
    if column.kind == "int":
        try:
            return int(raw)
        except ValueError as exc:
            raise CsvContractError("CSV_INT_INVALID", f"inteiro inválido: {column.name}") from exc
    try:
        number = float(raw)
    except ValueError as exc:
        raise CsvContractError("CSV_FLOAT_INVALID", f"float inválido: {column.name}") from exc
    if not math.isfinite(number):
        raise CsvContractError("CSV_NON_FINITE_FLOAT", f"float não finito: {column.name}")
    return number


def read_table_csv(path: str | Path, table: str) -> list[dict[str, Any]]:
    if table not in TABLE_SPECS:
        raise CsvContractError("CSV_TABLE_UNKNOWN", "tabela sem contrato CSV")
    columns = TABLE_SPECS[table]
    names = [column.name for column in columns]

    with Path(path).open("r", encoding="utf-8", newline="") as handle:
        reader = csv.reader(handle)
        header = next(reader, None)
        if header != names:
            raise CsvContractError("CSV_HEADER_MISMATCH", "cabeçalho CSV divergente")
        records: list[dict[str, Any]] = []
        for line_number, row in enumerate(reader, start=2):
            if len(row) != len(columns):
                raise CsvContractError(
                    "CSV_COLUMN_COUNT",
                    f"linha {line_number} com número de colunas inválido",
                )
            records.append(
                {
                    name: _parse_field(raw, column)
                    for name, raw, column in zip(names, row, columns, strict=True)
                }
            )
    return records


def export_all(conn: sqlite3.Connection, out_dir: str | Path) -> list[Path]:
    directory = Path(out_dir)
    return [write_table_csv(conn, table, directory / f"{table}.csv") for table in TABLE_SPECS]
