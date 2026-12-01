from __future__ import annotations

import ast
import json
import re
from pathlib import Path
from typing import Any

import pytest

from swingtrade.cli import main
from swingtrade.error_catalog import (
    CATALOG,
    CODES,
    FAMILIES,
    CatalogError,
    ErrorKind,
    catalog_payload,
    lookup,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC = PROJECT_ROOT / "src" / "swingtrade"
CODE_RE = re.compile(r"^[A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+$")


def _json(text: str) -> dict[str, Any]:
    return json.loads(text.strip().splitlines()[-1])


def raise_site_codes() -> set[str]:
    """Códigos passados explicitamente a exceções em `src/swingtrade`."""
    found: set[str] = set()
    for path in sorted(SRC.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Raise) or not isinstance(node.exc, ast.Call):
                continue
            candidates: list[ast.expr] = [*node.exc.args]
            candidates.extend(kw.value for kw in node.exc.keywords if kw.arg == "code")
            for candidate in candidates:
                if (
                    isinstance(candidate, ast.Constant)
                    and isinstance(candidate.value, str)
                    and CODE_RE.match(candidate.value)
                ):
                    found.add(candidate.value)
                    break
    return found


def test_every_raised_code_is_catalogued() -> None:
    unknown = sorted(raise_site_codes() - set(CODES))
    assert unknown == [], f"códigos fora do catálogo: {unknown}"


def test_catalog_codes_are_unique_across_families() -> None:
    seen: dict[str, str] = {}
    for family in FAMILIES:
        for code in family.codes:
            assert code not in seen, f"{code} também em {seen.get(code)}"
            seen[code] = family.name
    assert set(seen) == set(CODES)


def test_every_code_has_semantics() -> None:
    for code in CODES:
        spec = CATALOG[code]
        assert spec.meaning
        assert spec.action
        assert spec.modules
        assert spec.family in {family.name for family in FAMILIES}
        assert spec.kind in set(ErrorKind)


def test_guardrails_and_blocks_are_classified() -> None:
    assert CATALOG["EXECUTION_LIVE_ENABLED"].kind is ErrorKind.GUARDRAIL
    assert CATALOG["EXECUTION_LIVE_ENABLED"].kind is not ErrorKind.TECHNICAL
    assert CATALOG["EXECUTION_CONTROLLED_TEST_NOT_AUTHORIZED"].kind is ErrorKind.HUMAN_BLOCK
    assert CATALOG["LOCKBOX_NOT_AUTHORIZED"].kind is ErrorKind.HUMAN_BLOCK
    assert CATALOG["LOOKAHEAD_VIOLATION"].requires_decision_change is True
    assert CATALOG["PARTITION_CORRUPT"].rerun_after_fix is False


def test_provider_payload_errors_are_technical() -> None:
    for code in (
        "PROVIDER_USAGE_INVALID",
        "PROVIDER_LIMITS_INVALID",
        "PROVIDER_LIMIT_EXCEEDED",
    ):
        spec = CATALOG[code]
        assert spec.kind is ErrorKind.TECHNICAL
        assert spec.requires_decision_change is False
    assert CATALOG["PROVIDER_LIMITS_UNVERIFIED"].kind is ErrorKind.HUMAN_BLOCK


def test_unknown_code_fails_closed() -> None:
    with pytest.raises(CatalogError) as exc_info:
        lookup("CODIGO_QUE_NAO_EXISTE")
    assert exc_info.value.code == "ERROR_CODE_UNKNOWN"


def test_cli_lists_catalog(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["error-codes"]) == 0
    payload = _json(capsys.readouterr().out)
    assert payload["status"] == "OK"
    assert payload["codes"] == len(CODES)
    assert {family["name"] for family in payload["families"]} == {
        family.name for family in FAMILIES
    }


def test_cli_looks_up_single_code(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["error-codes", "--code", "LOOKAHEAD_VIOLATION"]) == 0
    payload = _json(capsys.readouterr().out)["spec"]
    assert payload["code"] == "LOOKAHEAD_VIOLATION"
    assert payload["technical"] is True
    assert payload["requires_decision_change"] is True


def test_cli_unknown_code_is_catalog_error(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["error-codes", "--code", "NAO_EXISTE_AQUI"]) == 2
    payload = _json(capsys.readouterr().err)
    assert payload["code"] == "ERROR_CODE_UNKNOWN"


def test_catalog_payload_is_deterministic() -> None:
    assert catalog_payload() == catalog_payload()
