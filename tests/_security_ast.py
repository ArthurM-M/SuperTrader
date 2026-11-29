from __future__ import annotations

import ast
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit

from swingtrade.core.execution import (
    ORDER_CAPABLE_MODULES,
    ORDER_MUTATING_SDK_METHODS,
    PAPER_ENDPOINT,
    PAPER_HOST,
)

_ALLOWED_HOSTS = frozenset({PAPER_HOST, "data.alpaca.markets", "localhost", "127.0.0.1"})


@dataclass(frozen=True, slots=True)
class Violation:
    module: str
    line: int
    code: str
    detail: str


def _parent_map(tree: ast.AST) -> dict[ast.AST, ast.AST]:
    parents: dict[ast.AST, ast.AST] = {}
    for parent in ast.walk(tree):
        for child in ast.iter_child_nodes(parent):
            parents[child] = parent
    return parents


def _enclosing_function(
    node: ast.AST,
    parents: dict[ast.AST, ast.AST],
) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
    current = parents.get(node)
    while current is not None:
        if isinstance(current, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return current
        current = parents.get(current)
    return None


def _is_guard_call(node: ast.AST) -> bool:
    if not isinstance(node, ast.Call):
        return False
    func = node.func
    if isinstance(func, ast.Name):
        return func.id == "require_paper_execution"
    if isinstance(func, ast.Attribute):
        return func.attr == "require_paper_execution"
    return False


def _call_name(node: ast.Call) -> str | None:
    func = node.func
    if isinstance(func, ast.Attribute):
        return func.attr
    if isinstance(func, ast.Name):
        return func.id
    if (
        isinstance(func, ast.Call)
        and isinstance(func.func, ast.Name)
        and func.func.id == "getattr"
        and len(func.args) >= 2
        and isinstance(func.args[1], ast.Constant)
        and isinstance(func.args[1].value, str)
    ):
        return func.args[1].value
    return None


def _check_order_call(
    node: ast.Call,
    module: str,
    authorized_modules: frozenset[str],
    parents: dict[ast.AST, ast.AST],
    violations: list[Violation],
) -> None:
    if module not in authorized_modules:
        violations.append(
            Violation(
                module,
                node.lineno,
                "ORDER_METHOD_OUTSIDE_AUTHORIZED_MODULE",
                "módulo não autorizado",
            )
        )

    enclosing = _enclosing_function(node, parents)
    if enclosing is None:
        violations.append(
            Violation(module, node.lineno, "ORDER_METHOD_AT_MODULE_LEVEL", "chamada fora de função")
        )
        return

    guarded = any(
        _is_guard_call(candidate)
        and candidate.lineno < node.lineno
        and _enclosing_function(candidate, parents) is enclosing
        for candidate in ast.walk(enclosing)
    )
    if not guarded:
        violations.append(
            Violation(
                module, node.lineno, "ORDER_METHOD_WITHOUT_GUARD", "sem require_paper_execution"
            )
        )


def _check_trading_client(
    node: ast.Call,
    module: str,
    violations: list[Violation],
) -> None:
    keywords = {keyword.arg: keyword.value for keyword in node.keywords if keyword.arg}

    paper = keywords.get("paper")
    if not (isinstance(paper, ast.Constant) and paper.value is True):
        violations.append(
            Violation(
                module,
                node.lineno,
                "TRADING_CLIENT_PAPER_REQUIRED",
                "paper=True explícito ausente",
            )
        )

    for key in ("url_override", "base_url"):
        value = keywords.get(key)
        if value is None:
            continue
        if not (isinstance(value, ast.Constant) and value.value == PAPER_ENDPOINT):
            violations.append(
                Violation(
                    module,
                    node.lineno,
                    "TRADING_CLIENT_CUSTOM_URL",
                    f"{key} não fixa o endpoint paper",
                )
            )


def _check_binding(
    node: ast.Assign | ast.AnnAssign,
    module: str,
    violations: list[Violation],
) -> None:
    value = node.value
    if value is None:
        return
    if isinstance(value, ast.Attribute) and value.attr in ORDER_MUTATING_SDK_METHODS:
        violations.append(
            Violation(
                module, node.lineno, "ORDER_METHOD_ALIASED", "método de ordem atribuído a alias"
            )
        )
    elif (
        isinstance(value, ast.Call)
        and isinstance(value.func, ast.Name)
        and value.func.id == "getattr"
        and len(value.args) >= 2
        and isinstance(value.args[1], ast.Constant)
        and value.args[1].value in ORDER_MUTATING_SDK_METHODS
    ):
        violations.append(
            Violation(module, node.lineno, "ORDER_METHOD_ALIASED", "getattr de método de ordem")
        )


def _check_string(
    value: str,
    module: str,
    line: int,
    authorized_modules: frozenset[str],
    violations: list[Violation],
) -> None:
    if "://" in value:
        host = urlsplit(value).hostname
        if host is not None and host not in _ALLOWED_HOSTS:
            violations.append(
                Violation(module, line, "LIVE_OR_UNAUTHORIZED_HOST", "host não autorizado")
            )
    if "/v2/orders" in value and module not in authorized_modules:
        violations.append(
            Violation(
                module,
                line,
                "ORDER_ENDPOINT_OUTSIDE_AUTHORIZED_MODULE",
                "endpoint de ordens",
            )
        )


def scan_source(
    source: str,
    module: str,
    authorized_modules: frozenset[str] = ORDER_CAPABLE_MODULES,
) -> list[Violation]:
    tree = ast.parse(source, filename=module)
    parents = _parent_map(tree)
    violations: list[Violation] = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = _call_name(node)
            if name in ORDER_MUTATING_SDK_METHODS:
                _check_order_call(node, module, authorized_modules, parents, violations)
            elif name == "TradingClient":
                _check_trading_client(node, module, violations)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            _check_binding(node, module, violations)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            _check_string(node.value, module, node.lineno, authorized_modules, violations)

    return violations


def scan_tree(
    root: str | Path,
    authorized_modules: frozenset[str] = ORDER_CAPABLE_MODULES,
) -> list[Violation]:
    base = Path(root)
    violations: list[Violation] = []
    for path in sorted(base.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        relative = path.relative_to(base)
        parts = list(relative.with_suffix("").parts)
        if parts[-1] == "__init__":
            parts = parts[:-1]
        module = ".".join(parts)
        violations.extend(scan_source(path.read_text(encoding="utf-8"), module, authorized_modules))
    return violations
