from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pytest
import yaml

from swingtrade import __version__
from swingtrade.cli import COMMAND_NAMES, build_parser, main
from swingtrade.status import (
    ALWAYS_MARKERS,
    MARKERS_BY_MODULE,
    MILESTONE_ORDER,
    SAFETY_MODULES,
    TEST_MARKERS,
    load_project_state,
    load_verified_state,
    verify_project_state,
)
from swingtrade.status import (
    test_files_for_marker as files_for_marker,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
STATE_PATH = PROJECT_ROOT / "project_state.yaml"
TESTS_DIR = PROJECT_ROOT / "tests"


def _json(text: str) -> dict[str, Any]:
    return json.loads(text.strip().splitlines()[-1])


def _mutated_state(tmp_path: Path, mutate: Any) -> Path:
    mapping = yaml.safe_load(STATE_PATH.read_text(encoding="utf-8"))
    assert isinstance(mapping, dict)
    mutate(mapping)
    path = tmp_path / "project_state.yaml"
    path.write_text(
        yaml.safe_dump(mapping, sort_keys=False, allow_unicode=True),
        encoding="utf-8",
    )
    return path


def _problems(path: Path) -> list[str]:
    state = load_project_state(path)
    return [problem.code for problem in verify_project_state(state, PROJECT_ROOT)]


def test_project_state_is_coherent() -> None:
    state = load_verified_state(STATE_PATH)
    assert state.package_version == __version__
    assert state.last_completed == "M2b"
    assert state.next == "M2c"
    assert state.milestones["M2a"].status == "PASS"
    assert state.milestones["M2a"].blocked_by == []
    assert state.milestones["M2b"].status == "PASS"
    assert state.milestones["M2b"].accepted == "2026-11-30"
    assert state.milestones["M2b"].blocked_by == []


def test_delegation_block_is_present() -> None:
    state = load_verified_state(STATE_PATH)
    delegated = " ".join(state.delegation.technical_delegation)
    reserved = " ".join(state.delegation.reserved_for_human)
    assert state.delegation.d039_status == "APPROVED"
    assert state.delegation.source == "docs/decisions.md"
    assert "refatorações que não alteram comportamento" in delegated
    assert "capital real" in reserved
    assert "ordens paper e campanhas" in reserved
    assert "avanço de milestone" in reserved


def test_status_reports_current_milestone(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["status"]) == 0
    payload = _json(capsys.readouterr().out)
    assert payload["status"] == "OK"
    assert payload["milestones"]["last_completed"] == "M2b"
    assert payload["milestones"]["next"] == "M2c"
    assert payload["milestones"]["next_status"] == "NOT_STARTED"
    assert [item["id"] for item in payload["active_blockers"]] == [
        "B-001",
        "B-002",
        "B-003",
        "B-004",
        "B-013",
        "B-014",
    ]
    assert payload["pending_approvals"] == ["D-017", "D-021", "D-026"]
    assert payload["delegation"]["d039_status"] == "APPROVED"
    assert payload["out_of_scope"]
    assert payload["criteria_satisfied"]
    assert payload["config"]["file_sha256"]
    assert payload["invariants"]["guardrails"] > 0


def test_status_is_deterministic(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["status"]) == 0
    first = capsys.readouterr().out
    assert main(["status"]) == 0
    second = capsys.readouterr().out
    assert first == second


def test_status_human_mode(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["status", "--format", "human"]) == 0
    out = capsys.readouterr().out
    assert "milestones:" in out
    assert "next: M2c" in out


def test_status_never_prints_credentials(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str], sentinel: str
) -> None:
    monkeypatch.setenv("ALPACA_PAPER_KEY_ID", sentinel)
    monkeypatch.setenv("ALPACA_PAPER_SECRET_KEY", sentinel)
    assert main(["doctor"]) == 0
    captured = capsys.readouterr()
    assert sentinel not in captured.out
    assert sentinel not in captured.err
    payload = _json(captured.out)
    assert payload["credentials"]["credentials"] == {
        "ALPACA_PAPER_KEY_ID": "present",
        "ALPACA_PAPER_SECRET_KEY": "present",
    }


def test_doctor_aggregates_diagnostics(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.delenv("ALPACA_PAPER_KEY_ID", raising=False)
    monkeypatch.delenv("ALPACA_PAPER_SECRET_KEY", raising=False)
    assert main(["doctor"]) == 0
    payload = _json(capsys.readouterr().out)
    assert payload["status"] == "OK"
    assert payload["checks"] == {
        "config": "OK",
        "sqlite": "OK",
        "calendar": "OK",
        "state": "OK",
    }
    assert payload["credentials"]["credentials"] == {
        "ALPACA_PAPER_KEY_ID": "absent",
        "ALPACA_PAPER_SECRET_KEY": "absent",
    }
    assert payload["calendar"]["sessions"] > 1000
    assert payload["lock"]["present"] in (True, False)
    assert payload["commands"]["blocked"]
    assert payload["next_milestone"]["id"] == "M2c"
    assert payload["next_milestone"]["requires_approval"] is True


def test_verify_milestone_ok(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["verify-milestone"]) == 0
    payload = _json(capsys.readouterr().out)
    assert payload["status"] == "OK"
    assert payload["last_completed"] == "M2b"


def test_next_milestone_payload(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["next-milestone"]) == 0
    payload = _json(capsys.readouterr().out)
    assert payload["next"]["id"] == "M2c"
    assert payload["next"]["blocked_by"] == ["B-001", "B-002", "B-003", "B-013", "B-014"]
    assert payload["next"]["test_gap_reason"]
    assert payload["next"]["command"] == 'pytest -m "safety or meta"'


def _set_next(mapping: dict[str, Any]) -> None:
    mapping["next"] = "M3"


def _unknown_approval(mapping: dict[str, Any]) -> None:
    mapping["pending_approvals"] = ["D-999"]


def _missing_file(mapping: dict[str, Any]) -> None:
    mapping["milestones"]["M1-B"]["files"] = ["docs/inexistente.md"]


def _no_gap_reason(mapping: dict[str, Any]) -> None:
    del mapping["milestones"]["M5"]["test_gap_reason"]


def _last_not_pass(mapping: dict[str, Any]) -> None:
    mapping["milestones"]["M2b"]["status"] = "PARTIAL"


def _bad_order(mapping: dict[str, Any]) -> None:
    mapping["order"] = ["M0", "M1-A"]


def _version_mismatch(mapping: dict[str, Any]) -> None:
    mapping["package_version"] = "9.9.9"


def _unknown_frozen_parameter(mapping: dict[str, Any]) -> None:
    mapping["invariants"]["frozen_parameters"].append("risk.parametro_inexistente")


@pytest.mark.parametrize(
    ("mutate", "code"),
    [
        (_set_next, "STATE_NEXT_INCONSISTENT"),
        (_unknown_approval, "STATE_UNKNOWN_REFERENCE"),
        (_missing_file, "STATE_MISSING_PATH"),
        (_no_gap_reason, "STATE_TEST_GAP_UNEXPLAINED"),
        (_last_not_pass, "STATE_LAST_NOT_PASS"),
        (_bad_order, "STATE_ORDER_MISMATCH"),
        (_version_mismatch, "STATE_VERSION_MISMATCH"),
        (_unknown_frozen_parameter, "STATE_UNKNOWN_REFERENCE"),
    ],
)
def test_verify_milestone_fails_explicitly(mutate: Any, code: str, tmp_path: Path) -> None:
    path = _mutated_state(tmp_path, mutate)
    assert code in _problems(path)


def test_incomplete_state_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "project_state.yaml"
    path.write_text("release: V9\n", encoding="utf-8")
    assert main(["status", "--state", str(path)]) == 2


def test_duplicate_key_state_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "project_state.yaml"
    path.write_text("release: V9\nrelease: V9\n", encoding="utf-8")
    assert main(["verify-milestone", "--state", str(path)]) == 2


def test_missing_state_file_is_rejected(tmp_path: Path) -> None:
    assert main(["status", "--state", str(tmp_path / "nao-existe.yaml")]) == 2


def test_every_test_module_is_categorized() -> None:
    modules = {path.stem for path in TESTS_DIR.glob("test_*.py")}
    assert modules == set(MARKERS_BY_MODULE)


def test_declared_markers_exist() -> None:
    for markers in MARKERS_BY_MODULE.values():
        assert set(markers) <= set(TEST_MARKERS)
    assert SAFETY_MODULES <= set(MARKERS_BY_MODULE)


def test_marker_files_exist() -> None:
    for marker in TEST_MARKERS:
        for relative in files_for_marker(marker):
            assert (PROJECT_ROOT / relative).is_file(), relative


def test_safety_covers_required_topics() -> None:
    required = {
        "test_security_invariants",
        "test_network_guard",
        "test_config_security",
        "test_config_validation",
        "test_period_guard",
        "test_pit_models",
        "test_schema_migration",
        "test_scheduler_idempotency",
        "test_manifest",
    }
    assert required <= SAFETY_MODULES


def test_command_names_match_parser() -> None:
    parser = build_parser()
    subparsers = [
        action for action in parser._actions if isinstance(action, argparse._SubParsersAction)
    ]
    assert len(subparsers) == 1
    assert set(subparsers[0].choices) == set(COMMAND_NAMES)


def test_verification_plan_payload(capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["verification-plan"]) == 0
    payload = _json(capsys.readouterr().out)
    assert payload["always"] == list(ALWAYS_MARKERS)
    assert payload["commands"]["always"] == 'pytest -m "safety or meta"'
    assert payload["commands"]["full"] == "pytest"
    assert payload["groups"]["config"]["modules"] > 0
    assert payload["milestones"]["M1-A"]["test_markers"] == ["m1"]


def test_milestone_order_matches_plan() -> None:
    assert MILESTONE_ORDER[0] == "M0"
    assert MILESTONE_ORDER[-1] == "I3"
    assert "M1-B" in MILESTONE_ORDER
