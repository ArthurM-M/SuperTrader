"""Estado único do projeto, diagnóstico agregado e plano de verificação.

Somente leitura por contrato: nenhuma função deste módulo envia ordens, inicia
campanha, cria timers/serviços, executa etapas do scheduler, abre rede ou escreve
no banco/Parquet. SQLite é aberto em modo `ro` e apenas para leitura de metadados.

Fontes de verdade: `project_state.yaml` (IDs, status e caminhos), `config.yaml`
(valores numéricos) e `docs/decisions.md` (texto normativo de decisões/bloqueios).
O comando `verify-milestone` cruza os três e falha com código estável quando o
estado está incompleto, ambíguo ou aponta para referência inexistente.
"""

from __future__ import annotations

import re
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from swingtrade import __version__
from swingtrade.broker.credentials import credential_presence
from swingtrade.config.errors import ConfigError
from swingtrade.config.loader import LoadedConfig, load_config
from swingtrade.data.calendar import (
    CALENDAR_END,
    CALENDAR_START,
    CalendarError,
    TradingCalendar,
    verify_calendar_artifact,
)
from swingtrade.storage.sqlite import SCHEMA_VERSION
from swingtrade.strict_yaml import load_unique_mapping

PROJECT_STATE_FILE = "project_state.yaml"
DECISIONS_FILE = Path("docs") / "decisions.md"

MILESTONE_ORDER: tuple[str, ...] = (
    "M0",
    "M1-A",
    "M1-B",
    "M2a",
    "M2b",
    "M2c",
    "M3",
    "M4",
    "M5",
    "M6",
    "M7",
    "I1",
    "I2",
    "I3",
)

# Markers estáveis. `safety` e `meta` rodam em qualquer milestone.
TEST_MARKERS: tuple[str, ...] = (
    "config",
    "security",
    "pit",
    "calendar",
    "scheduler",
    "storage",
    "safety",
    "meta",
    "m0",
    "m1",
    "m2a",
    "m2b",
    "m2c",
    "m3",
    "m4",
    "m5",
    "m6",
    "m7",
)

ALWAYS_MARKERS: tuple[str, ...] = ("safety", "meta")

# Categorização única dos testes. `tests/conftest.py` e `verification-plan` leem
# esta tabela; adicionar um módulo de teste sem entrada aqui falha em `test_status`.
MARKERS_BY_MODULE: dict[str, tuple[str, ...]] = {
    "test_broker_client": ("security", "m2a", "m2b"),
    "test_calendar": ("calendar", "m1"),
    "test_cli": ("config", "m0", "m2b", "m2c"),
    "test_cli_m1": ("m1",),
    "test_config_hash": ("config", "m0"),
    "test_config_policy": ("config", "m0"),
    "test_config_security": ("config", "m0"),
    "test_config_spec_consistency": ("config", "m0"),
    "test_config_validation": ("config", "m0"),
    "test_corporate_actions": ("pit", "m1"),
    "test_controlled_order": ("security", "m2b"),
    "test_csv_export": ("storage", "m0"),
    "test_error_catalog": ("meta",),
    "test_g1_status": ("config", "m0"),
    "test_instance_lock": ("security", "m0"),
    "test_instruments": ("pit", "m1"),
    "test_logging": ("security", "m0"),
    "test_manifest": ("storage", "m1"),
    "test_network_guard": ("security", "m0"),
    "test_parquet_store": ("storage", "m1"),
    "test_period_guard": ("config", "m0"),
    "test_pit_cancellation": ("pit", "m1"),
    "test_pit_models": ("pit", "m1"),
    "test_pit_store": ("pit", "m1"),
    "test_publication": ("storage", "m1"),
    "test_quota_ledger": ("storage", "m2c"),
    "test_quota_preflight": ("safety", "m2c"),
    "test_scheduler_idempotency": ("scheduler", "m1"),
    "test_scheduler_plan": ("scheduler", "m1"),
    "test_schema_migration": ("storage", "m1", "m2c"),
    "test_security_invariants": ("security", "m0", "m2b"),
    "test_status": ("meta",),
    "test_storage_schema": ("storage", "m1", "m2c"),
    "test_time": ("calendar", "m1"),
    "test_trials_ledger": ("storage", "m0"),
}

# Obrigatórios em qualquer milestone: segurança, rede, credenciais, live, ordens
# desabilitadas, look-ahead, hashes, migração de schema e idempotência.
SAFETY_MODULES: frozenset[str] = frozenset(
    {
        "test_broker_client",
        "test_config_policy",
        "test_config_security",
        "test_config_validation",
        "test_instance_lock",
        "test_manifest",
        "test_network_guard",
        "test_parquet_store",
        "test_period_guard",
        "test_pit_cancellation",
        "test_pit_models",
        "test_publication",
        "test_quota_ledger",
        "test_quota_preflight",
        "test_scheduler_idempotency",
        "test_schema_migration",
        "test_security_invariants",
        "test_storage_schema",
    }
)

# Comandos conceitualmente bloqueados na V9 (não existem no parser).
BLOCKED_COMMANDS: tuple[str, ...] = (
    "submit-order",
    "cancel-order",
    "start-campaign",
    "enable-strategy-orders",
    "live",
    "backfill",
    "fetch-remote",
)

DECISION_REF_RE = re.compile(r"\b([DB]-\d{3})\b")

MilestoneStatus = Literal[
    "PASS", "PARTIAL", "NOT_STARTED", "BLOCKED", "IN_PROGRESS", "FAIL", "DEFERRED"
]


class ProjectStateError(Exception):
    """Estado do projeto ausente, incompleto, ambíguo ou inconsistente."""

    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


@dataclass(frozen=True, slots=True)
class Problem:
    code: str
    detail: str


class _Model(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class MilestoneEntry(_Model):
    title: str = Field(min_length=1)
    status: MilestoneStatus
    accepted: str | None = None
    evidence: list[str] = Field(min_length=1)
    files: list[str] = Field(default_factory=list)
    test_markers: list[str] = Field(default_factory=list)
    test_gap_reason: str | None = None
    blocked_by: list[str] = Field(default_factory=list)
    requires_approval: bool


class BlockerEntry(_Model):
    label: str = Field(min_length=1)
    blocks: list[str] = Field(min_length=1)


class CriterionEntry(_Model):
    milestone: str = Field(min_length=1)
    ids: str = Field(min_length=1)
    status: MilestoneStatus
    evidence: str = Field(min_length=1)


class InvariantsEntry(_Model):
    source: str = Field(min_length=1)
    frozen_parameters: list[str] = Field(min_length=1)
    guardrails: list[str] = Field(min_length=1)


class DelegationEntry(_Model):
    source: str = Field(min_length=1)
    d039_status: Literal["PROPOSED", "APPROVED"]
    technical_delegation: list[str] = Field(min_length=1)
    reserved_for_human: list[str] = Field(min_length=1)


class ProjectState(_Model):
    release: str = Field(min_length=1)
    package_version: str = Field(min_length=1)
    state_updated: str = Field(min_length=1)
    order: list[str] = Field(min_length=1)
    last_completed: str = Field(min_length=1)
    next: str = Field(min_length=1)
    milestones: dict[str, MilestoneEntry]
    blockers: dict[str, BlockerEntry]
    pending_approvals: list[str]
    criteria: list[CriterionEntry]
    out_of_scope: list[str] = Field(min_length=1)
    invariants: InvariantsEntry
    delegation: DelegationEntry


def load_project_state(path: str | Path = PROJECT_STATE_FILE) -> ProjectState:
    """Carrega o YAML estrito e valida a forma; não verifica coerência semântica."""
    resolved = Path(path)
    try:
        mapping = load_unique_mapping(resolved)
    except ConfigError as exc:
        raise ProjectStateError("STATE_UNREADABLE", str(exc)) from exc
    try:
        return ProjectState.model_validate(mapping)
    except ValidationError as exc:
        details = "; ".join(
            f"{'.'.join(str(part) for part in error['loc'])}: {error['msg']}"
            for error in exc.errors()
        )
        raise ProjectStateError("STATE_INCOMPLETE", details) from exc


def decisions_ids(root: Path) -> set[str]:
    """IDs de decisão/bloqueio declarados em docs/decisions.md."""
    path = root / DECISIONS_FILE
    if not path.is_file():
        return set()
    return set(DECISION_REF_RE.findall(path.read_text(encoding="utf-8")))


def test_files_for_marker(marker: str) -> tuple[str, ...]:
    """Arquivos de teste que carregam o marker, na ordem declarada."""
    return tuple(
        f"tests/{module}.py"
        for module, markers in sorted(MARKERS_BY_MODULE.items())
        if marker in markers
    )


def _existing(root: Path, relative: str) -> bool:
    return (root / relative).is_file()


def _config_has_path(mapping: dict[str, object], dotted: str) -> bool:
    """Confere que o caminho pontuado existe em `config.yaml` (sem ler valor)."""
    node: object = mapping
    for part in dotted.split("."):
        if not isinstance(node, dict) or part not in node:
            return False
        node = node[part]
    return True


def verify_project_state(state: ProjectState, root: Path) -> list[Problem]:
    """Verifica coerência entre estado declarado, arquivos, testes e decisões."""
    problems: list[Problem] = []

    if state.package_version != __version__:
        problems.append(
            Problem(
                "STATE_VERSION_MISMATCH",
                f"package_version {state.package_version} != {__version__}",
            )
        )
    if tuple(state.order) != MILESTONE_ORDER:
        problems.append(Problem("STATE_ORDER_MISMATCH", "ordem de milestones difere do contrato"))
    missing = sorted(set(MILESTONE_ORDER) - set(state.milestones))
    extra = sorted(set(state.milestones) - set(MILESTONE_ORDER))
    if missing or extra:
        problems.append(
            Problem(
                "STATE_MILESTONE_SET_MISMATCH",
                f"faltando={missing} desconhecidos={extra}",
            )
        )

    if state.last_completed not in MILESTONE_ORDER:
        problems.append(
            Problem("STATE_UNKNOWN_REFERENCE", f"last_completed={state.last_completed}")
        )
        return problems

    index = MILESTONE_ORDER.index(state.last_completed)
    completed = state.milestones.get(state.last_completed)
    if completed is None:
        problems.append(
            Problem("STATE_UNKNOWN_REFERENCE", f"milestone {state.last_completed} ausente")
        )
        return problems
    if completed.status != "PASS":
        problems.append(
            Problem(
                "STATE_LAST_NOT_PASS",
                f"{state.last_completed} está {completed.status}, não PASS",
            )
        )

    expected_next = MILESTONE_ORDER[index + 1] if index + 1 < len(MILESTONE_ORDER) else None
    if state.next != expected_next:
        problems.append(
            Problem("STATE_NEXT_INCONSISTENT", f"next={state.next} esperado={expected_next}")
        )
    if state.milestones.get(state.next, completed).status == "PASS":
        problems.append(Problem("STATE_NEXT_INCONSISTENT", f"{state.next} é o próximo e está PASS"))

    for position, name in enumerate(MILESTONE_ORDER):
        entry = state.milestones.get(name)
        if entry is None:
            continue
        if position < index and entry.status not in {"PASS", "DEFERRED"}:
            problems.append(
                Problem(
                    "STATE_STATUS_ORDER",
                    f"{name} anterior a {state.last_completed} com status {entry.status}",
                )
            )
        if position > index and entry.status in {"PASS", "PARTIAL"}:
            problems.append(
                Problem(
                    "STATE_STATUS_ORDER",
                    f"{name} posterior a {state.last_completed} com status {entry.status}",
                )
            )
        for reference in [*entry.evidence, *entry.files]:
            if not _existing(root, reference):
                problems.append(Problem("STATE_MISSING_PATH", f"{name}: {reference}"))
        for marker in entry.test_markers:
            if marker not in TEST_MARKERS:
                problems.append(Problem("STATE_UNKNOWN_MARKER", f"{name}: {marker}"))
            elif not test_files_for_marker(marker):
                problems.append(Problem("STATE_EMPTY_TEST_GROUP", f"{name}: marker {marker}"))
        if not entry.test_markers and not entry.test_gap_reason:
            problems.append(
                Problem(
                    "STATE_TEST_GAP_UNEXPLAINED",
                    f"{name}: sem marker de teste e sem justificativa declarada",
                )
            )
        for blocker_id in entry.blocked_by:
            if blocker_id not in state.blockers:
                problems.append(
                    Problem("STATE_UNKNOWN_REFERENCE", f"{name}: bloqueio {blocker_id}")
                )

    for blocker_id, blocker in sorted(state.blockers.items()):
        for target in blocker.blocks:
            if target not in state.milestones:
                problems.append(
                    Problem(
                        "STATE_UNKNOWN_REFERENCE",
                        f"bloqueio {blocker_id} aponta para {target}",
                    )
                )

    known_ids = decisions_ids(root)
    if not known_ids:
        problems.append(
            Problem("STATE_MISSING_PATH", f"{DECISIONS_FILE.as_posix()} ausente ou vazio")
        )
    else:
        for blocker_id in sorted(state.blockers):
            if blocker_id not in known_ids:
                problems.append(Problem("STATE_UNKNOWN_REFERENCE", f"bloqueio {blocker_id}"))
        for approval in state.pending_approvals:
            if approval not in known_ids:
                problems.append(Problem("STATE_UNKNOWN_REFERENCE", f"aprovação {approval}"))

    for criterion in state.criteria:
        if criterion.milestone not in state.milestones:
            problems.append(
                Problem(
                    "STATE_UNKNOWN_REFERENCE",
                    f"critério aponta para milestone {criterion.milestone}",
                )
            )
        if not _existing(root, criterion.evidence):
            problems.append(
                Problem(
                    "STATE_MISSING_PATH",
                    f"critério {criterion.ids}: {criterion.evidence}",
                )
            )

    if not _existing(root, state.invariants.source):
        problems.append(
            Problem("STATE_MISSING_PATH", f"invariants.source: {state.invariants.source}")
        )
    if not _existing(root, state.delegation.source):
        problems.append(
            Problem("STATE_MISSING_PATH", f"delegation.source: {state.delegation.source}")
        )
    config_mapping: dict[str, object] | None
    config_problem: Problem | None
    try:
        config_mapping = load_unique_mapping(root / "config.yaml")
    except ConfigError as exc:
        config_mapping = None
        config_problem = Problem("STATE_MISSING_PATH", f"config.yaml: {exc.code}")
    else:
        config_problem = None
    if config_mapping is None:
        problems.append(config_problem or Problem("STATE_MISSING_PATH", "config.yaml"))
    else:
        for path in state.invariants.frozen_parameters:
            if not _config_has_path(config_mapping, path):
                problems.append(Problem("STATE_UNKNOWN_REFERENCE", f"parâmetro congelado {path}"))
    return problems


def load_verified_state(
    path: str | Path = PROJECT_STATE_FILE, *, root: Path | None = None
) -> ProjectState:
    """Carrega e verifica; qualquer problema vira falha explícita."""
    state = load_project_state(path)
    base = root if root is not None else Path(path).resolve().parent
    problems = verify_project_state(state, base)
    if problems:
        raise ProjectStateError(
            problems[0].code,
            "; ".join(f"{problem.code}: {problem.detail}" for problem in problems),
        )
    return state


def resolve_db_path(loaded: LoadedConfig, configured: str | None = None) -> Path:
    """Caminho do SQLite canônico a partir da configuração carregada."""
    root = Path(loaded.config.app.project_root)
    if not root.is_absolute():
        root = loaded.path.resolve().parent / root
    db_path = Path(configured or loaded.config.data.sqlite_db)
    return db_path if db_path.is_absolute() else root / db_path


def config_diagnostics(config_path: Path) -> tuple[LoadedConfig | None, dict[str, object]]:
    """Status e hashes da configuração; nunca ecoa segredo."""
    try:
        loaded = load_config(config_path)
    except ConfigError as exc:
        return None, {"status": "INVALID", "code": exc.code, "path": str(config_path)}
    return loaded, {
        "status": "OK",
        "path": str(config_path),
        "file_sha256": loaded.file_sha256,
        "semantic_hash": loaded.semantic_hash,
        "mode": loaded.config.app.mode,
        "campaign_enabled": loaded.config.paper.campaign_enabled,
        "strategy_orders_enabled": loaded.config.paper.strategy_orders_enabled,
    }


def _db_diagnostics(path: Path) -> dict[str, object]:
    if not path.is_file():
        return {
            "status": "NOT_INITIALIZED",
            "path": str(path),
            "present": False,
            "user_version": None,
            "expected_version": SCHEMA_VERSION,
            "integrity": "NOT_CHECKED",
        }
    try:
        conn = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    except sqlite3.Error:
        return {
            "status": "UNAVAILABLE",
            "path": str(path),
            "present": True,
            "user_version": None,
            "expected_version": SCHEMA_VERSION,
            "integrity": "UNKNOWN",
        }
    try:
        row = conn.execute("PRAGMA user_version").fetchone()
        version = int(row[0]) if row is not None else 0
        integrity_row = conn.execute("PRAGMA integrity_check").fetchone()
        integrity = str(integrity_row[0]) if integrity_row is not None else "UNKNOWN"
    except sqlite3.Error:
        return {
            "status": "UNAVAILABLE",
            "path": str(path),
            "present": True,
            "user_version": None,
            "expected_version": SCHEMA_VERSION,
            "integrity": "UNKNOWN",
        }
    finally:
        conn.close()
    return {
        "status": "OK" if integrity == "ok" else "CORRUPT",
        "path": str(path),
        "present": True,
        "user_version": version,
        "expected_version": SCHEMA_VERSION,
        "integrity": "OK" if integrity == "ok" else integrity,
    }


def _calendar_diagnostics() -> dict[str, object]:
    try:
        meta = verify_calendar_artifact()
        calendar = TradingCalendar.load()
        sessions = calendar.sessions_between(CALENDAR_START, CALENDAR_END)
    except CalendarError as exc:
        return {"status": "INVALID", "code": exc.code}
    return {
        "status": "OK",
        "start": CALENDAR_START.isoformat(),
        "end": CALENDAR_END.isoformat(),
        "sessions": len(sessions),
        "early_closes": sum(1 for session in sessions if session.early_close),
        "schedule_sha256": meta["files"]["nyse_schedule.csv"]["sha256"],
        "parity_role": "CONSISTENCY_NOT_INDEPENDENT",
    }


def _lock_diagnostics(loaded: LoadedConfig | None) -> dict[str, object]:
    if loaded is None:
        return {"status": "UNKNOWN"}
    root = Path(loaded.config.app.project_root)
    if not root.is_absolute():
        root = loaded.path.resolve().parent / root
    path = Path(loaded.config.app.single_instance_lock)
    resolved = path if path.is_absolute() else root / path
    # Nunca adquire o lock aqui: adquirir cria arquivo e altera o runtime.
    return {"status": "OK", "path": str(resolved), "present": resolved.exists()}


def _tests_for(entry: MilestoneEntry) -> list[str]:
    files: list[str] = []
    for marker in entry.test_markers:
        files.extend(test_files_for_marker(marker))
    return sorted(dict.fromkeys(files))


def build_status(state: ProjectState, *, config: dict[str, object]) -> dict[str, object]:
    """Visão única do estado: milestone atual, bloqueios, aprovações e escopo."""
    entry = state.milestones[state.next]
    index = MILESTONE_ORDER.index(state.last_completed)
    active_blockers = [
        {"id": blocker_id, "label": blocker.label}
        for blocker_id, blocker in sorted(state.blockers.items())
        if state.next in blocker.blocks
    ]
    return {
        "status": "OK",
        "project": {
            "release": state.release,
            "package_version": __version__,
            "state_updated": state.state_updated,
            "schema_version": SCHEMA_VERSION,
        },
        "config": config,
        "milestones": {
            "last_completed": state.last_completed,
            "completed": list(MILESTONE_ORDER[: index + 1]),
            "next": state.next,
            "next_title": entry.title,
            "next_status": entry.status,
            "next_requires_approval": entry.requires_approval,
        },
        "active_blockers": active_blockers,
        "open_blockers": sorted(state.blockers),
        "pending_approvals": sorted(state.pending_approvals),
        "next_files": sorted(entry.files),
        "next_tests": _tests_for(entry),
        "criteria_satisfied": [
            {
                "milestone": criterion.milestone,
                "ids": criterion.ids,
                "status": criterion.status,
                "evidence": criterion.evidence,
            }
            for criterion in state.criteria
        ],
        "out_of_scope": list(state.out_of_scope),
        "delegation": {
            "source": state.delegation.source,
            "d039_status": state.delegation.d039_status,
            "technical_delegation": list(state.delegation.technical_delegation),
            "reserved_for_human": list(state.delegation.reserved_for_human),
        },
        "invariants": {
            "source": state.invariants.source,
            "frozen_parameters": len(state.invariants.frozen_parameters),
            "guardrails": len(state.invariants.guardrails),
        },
    }


def build_doctor(
    state: ProjectState,
    *,
    config_path: Path,
    commands: Sequence[str],
) -> dict[str, object]:
    """Diagnóstico agregado; nunca abre rede, nunca envia ordem, nunca escreve."""
    loaded, config = config_diagnostics(config_path)
    db = _db_diagnostics(resolve_db_path(loaded)) if loaded is not None else {"status": "UNKNOWN"}
    credentials: dict[str, object] = {"status": "UNKNOWN"}
    if loaded is not None:
        prefix = loaded.config.broker.credentials_env_prefix
        credentials = {
            "status": "OK",
            "env_prefix": prefix,
            "credentials": credential_presence(prefix),
        }
    calendar = _calendar_diagnostics()
    entry = state.milestones[state.next]
    active_blockers = sorted(
        blocker_id for blocker_id, blocker in state.blockers.items() if state.next in blocker.blocks
    )
    checks = {
        "config": config["status"],
        "sqlite": "OK" if db.get("status") in {"OK", "NOT_INITIALIZED"} else "FAIL",
        "calendar": calendar["status"],
        "state": "OK",
    }
    allowed = sorted(command for command in commands if command not in set(BLOCKED_COMMANDS))
    return {
        "status": "OK" if all(value == "OK" for value in checks.values()) else "FAIL",
        "checks": checks,
        "project": {
            "release": state.release,
            "package_version": __version__,
            "state_updated": state.state_updated,
        },
        "config": config,
        "sqlite": db,
        "calendar": calendar,
        "lock": _lock_diagnostics(loaded),
        "credentials": credentials,
        "next_milestone": {
            "id": state.next,
            "title": entry.title,
            "status": entry.status,
            "requires_approval": entry.requires_approval,
            "blocked_by": sorted(entry.blocked_by),
            "active_blockers": active_blockers,
            "pending_approvals": sorted(state.pending_approvals),
            "files": sorted(entry.files),
            "tests": _tests_for(entry),
        },
        "commands": {"allowed": allowed, "blocked": list(BLOCKED_COMMANDS)},
    }


def _command_for(markers: Sequence[str]) -> str:
    extra = [marker for marker in markers if marker not in ALWAYS_MARKERS]
    expression = " or ".join([*ALWAYS_MARKERS, *extra])
    return f'pytest -m "{expression}"'


def build_verification_plan(state: ProjectState) -> dict[str, object]:
    """Plano de verificação: markers estáveis, arquivos e comando por milestone."""
    groups: dict[str, object] = {}
    for marker in TEST_MARKERS:
        files = test_files_for_marker(marker)
        if files:
            groups[marker] = {"files": list(files), "modules": len(files)}
    milestones: dict[str, object] = {}
    for name in MILESTONE_ORDER:
        entry = state.milestones[name]
        milestones[name] = {
            "status": entry.status,
            "test_markers": list(entry.test_markers),
            "files": _tests_for(entry),
            "command": _command_for(entry.test_markers),
        }
    return {
        "status": "OK",
        "always": list(ALWAYS_MARKERS),
        "groups": groups,
        "milestones": milestones,
        "commands": {
            "always": _command_for(()),
            "next": _command_for(state.milestones[state.next].test_markers),
            "full": "pytest",
        },
    }


def next_milestone_payload(state: ProjectState) -> dict[str, object]:
    """Milestone atual e tudo o que é preciso abrir antes de implementar."""
    entry = state.milestones[state.next]
    active_blockers = [
        {"id": blocker_id, "label": blocker.label}
        for blocker_id, blocker in sorted(state.blockers.items())
        if state.next in blocker.blocks
    ]
    return {
        "status": "OK",
        "last_completed": state.last_completed,
        "next": {
            "id": state.next,
            "title": entry.title,
            "status": entry.status,
            "accepted": entry.accepted,
            "requires_approval": entry.requires_approval,
            "blocked_by": sorted(entry.blocked_by),
            "active_blockers": active_blockers,
            "pending_approvals": sorted(state.pending_approvals),
            "files": sorted(entry.files),
            "tests": _tests_for(entry),
            "test_markers": list(entry.test_markers),
            "test_gap_reason": entry.test_gap_reason,
            "command": _command_for(entry.test_markers),
        },
        "out_of_scope": list(state.out_of_scope),
    }


def _human_value(value: object) -> str:
    if isinstance(value, dict):
        return ", ".join(f"{key}={_human_value(item)}" for key, item in value.items())
    if isinstance(value, list):
        return ", ".join(_human_value(item) for item in value) or "-"
    return "null" if value is None else str(value)


def render_human(payload: dict[str, object]) -> str:
    """Modo humano compacto: mesma fonte do JSON, sem inventar campos."""
    lines: list[str] = []
    for key, value in payload.items():
        if isinstance(value, dict):
            lines.append(f"{key}:")
            lines.extend(f"  {sub}: {_human_value(item)}" for sub, item in value.items())
        else:
            lines.append(f"{key}: {_human_value(value)}")
    return "\n".join(lines)
