"""Catálogo compacto dos códigos de erro emitidos pelo pacote.

Objetivo: um agente não precisa inferir o comportamento de um código novo. Cada
código pertence a uma família com semântica declarada (significado, módulo que o
gera, ação recomendada, se é bloqueio humano, se é falha técnica, se exige rerun e
se exige mudança de decisão). Exceções pontuais ficam em `_OVERRIDES`.

Regras:
- um código por situação: reaproveite o código existente em vez de criar variante;
- código desconhecido é erro de catálogo (`ERROR_CODE_UNKNOWN`), não suposição;
- este módulo é somente leitura e não abre rede nem banco.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ErrorKind(StrEnum):
    TECHNICAL = "technical"
    HUMAN_BLOCK = "human_block"
    GUARDRAIL = "guardrail"


class CatalogError(Exception):
    """Código ausente do catálogo ou consulta inválida."""

    code = "ERROR_CODE_UNKNOWN"

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(f"{self.code}: {message}")


@dataclass(frozen=True, slots=True)
class ErrorFamily:
    name: str
    modules: tuple[str, ...]
    meaning: str
    action: str
    kind: ErrorKind
    rerun_after_fix: bool
    requires_decision_change: bool
    codes: tuple[str, ...]


FAMILIES: tuple[ErrorFamily, ...] = (
    ErrorFamily(
        name="config",
        modules=("swingtrade.config",),
        meaning="config.yaml inválido, inseguro, incompleto ou flag de runtime proibida",
        action="corrigir config.yaml/segredo e repetir a validação; nunca afrouxar o schema",
        kind=ErrorKind.TECHNICAL,
        rerun_after_fix=True,
        requires_decision_change=False,
        codes=(
            "CONFIG_CREDENTIAL_PREFIX_INVALID",
            "CONFIG_DUPLICATE_KEY",
            "CONFIG_ERROR",
            "CONFIG_FILE_ERROR",
            "CONFIG_INVALID",
            "CONFIG_POLICY_VIOLATION",
            "CONFIG_SECRET_FLAG_INVALID",
            "CONFIG_SECRET_KEY_FORBIDDEN",
            "CONFIG_SECRET_VALUE_DETECTED",
            "M0_EXECUTION_FLAGS_MUST_BE_FALSE",
            "PROFILE_NOT_IMPLEMENTED",
        ),
    ),
    ErrorFamily(
        name="security",
        modules=("swingtrade.core.execution", "swingtrade.core.lock"),
        meaning="guardrail de execução paper ou lock de instância violado",
        action="não contornar: corrigir controles/credenciais ou liberar o lock legitimamente",
        kind=ErrorKind.GUARDRAIL,
        rerun_after_fix=False,
        requires_decision_change=False,
        codes=(
            "EXECUTION_CAMPAIGN_DISABLED",
            "EXECUTION_CONTROLLED_TEST_NOT_AUTHORIZED",
            "EXECUTION_ENDPOINT_NOT_PAPER",
            "EXECUTION_HOST_ALLOWLIST_INVALID",
            "EXECUTION_INTENT_INVALID",
            "EXECUTION_LIVE_ENABLED",
            "EXECUTION_MODE_NOT_PAPER",
            "EXECUTION_NOT_PAPER_ONLY",
            "EXECUTION_STRATEGY_ORDERS_DISABLED",
            "LOCK_FAILED",
            "LOCK_HELD",
            "LOCK_OPEN_FAILED",
        ),
    ),
    ErrorFamily(
        name="broker",
        modules=("swingtrade.broker",),
        meaning="adaptador Alpaca Paper falhou (credenciais, endpoint, rede ou ordem)",
        action="conferir credenciais/endpoint/host; não contornar os guardrails paper",
        kind=ErrorKind.TECHNICAL,
        rerun_after_fix=True,
        requires_decision_change=False,
        codes=(
            "ALPACA_CREDENTIALS_MISSING",
            "ALPACA_DATA_ENDPOINT_INVALID",
            "ALPACA_ENDPOINT_NOT_PAPER",
            "ALPACA_REQUEST_FAILED",
            "CONTROLLED_ORDER_APPROVAL_INVALID",
            "CONTROLLED_ORDER_INVALID",
            "CONTROLLED_ORDER_LIMIT_NOT_SAFE",
            "CONTROLLED_ORDER_LIMIT_MARKETABLE",
            "CONTROLLED_ORDER_MARKET_CLOSED",
            "CONTROLLED_ORDER_QUOTE_INVALID",
            "CONTROLLED_ORDER_QUOTE_MISSING",
            "CONTROLLED_ORDER_QUOTE_STALE",
            "CONTROLLED_ORDER_QUOTE_UNAVAILABLE",
            "CONTROLLED_ORDER_RECONCILIATION_REQUIRED",
            "CONTROLLED_ORDER_SUBMISSION_UNKNOWN",
        ),
    ),
    ErrorFamily(
        name="provider",
        modules=("swingtrade.data.quota", "swingtrade.storage.quota_ledger"),
        meaning="auditoria, limite ou uso de provedor gratuito bloqueou uma operação",
        action=(
            "obter evidência oficial confirmada; nunca girar contas, "
            "contornar cota ou reduzir universo"
        ),
        kind=ErrorKind.HUMAN_BLOCK,
        rerun_after_fix=True,
        requires_decision_change=True,
        codes=(
            "PROVIDER_QUOTA_BLOCKED",
            "PROVIDER_LIMITS_UNVERIFIED",
            "PROVIDER_LIMITS_INVALID",
            "PROVIDER_LIMIT_UNKNOWN",
            "PROVIDER_LIMIT_EXCEEDED",
            "PROVIDER_USAGE_INVALID",
            "PROVIDER_ACCOUNT_ROTATION",
        ),
    ),
    ErrorFamily(
        name="periods",
        modules=("swingtrade.data.periods",),
        meaning="trava de períodos/lockbox recusou leitura ou avaliação",
        action="respeitar a janela do run_type; lockbox exige freeze autorizado",
        kind=ErrorKind.GUARDRAIL,
        rerun_after_fix=False,
        requires_decision_change=False,
        codes=(
            "EVAL_AFTER_RUN_END",
            "EVAL_BEFORE_RUN_START",
            "INVALID_DATE",
            "INVALID_PURPOSE",
            "LOCKBOX_NOT_AUTHORIZED",
            "READ_AFTER_RUN_END",
            "READ_BEFORE_FLOOR",
            "UNKNOWN_RUN_TYPE",
        ),
    ),
    ErrorFamily(
        name="pit",
        modules=(
            "swingtrade.data.pit",
            "swingtrade.data.instruments",
            "swingtrade.data.corporate_actions",
        ),
        meaning="dado point-in-time, identidade de instrumento ou ação corporativa inconsistente",
        action="corrigir versionamento/identidade/dado e repetir; nunca usar dado futuro",
        kind=ErrorKind.TECHNICAL,
        rerun_after_fix=False,
        requires_decision_change=False,
        codes=(
            "ACTION_OUTSIDE_SESSION",
            "ALIAS_KIND_INVALID",
            "AMBIGUOUS_ENTITY",
            "AMBIGUOUS_VERSION",
            "CANCEL_STATUS_INCONSISTENT",
            "CANCEL_TARGET_MISMATCH",
            "CANCEL_TARGET_SELF",
            "CANCEL_TARGET_UNKNOWN",
            "CORPORATE_ACTION_CONFLICT",
            "DIVIDEND_AMOUNT_MISSING",
            "DIVIDEND_AMOUNT_NEGATIVE",
            "EMPTY_LOGICAL_KEY",
            "IDENTITY_SPLIT_WITHOUT_EVIDENCE",
            "LINK_SELF_REFERENCE",
            "LINK_TYPE_INVALID",
            "LINK_WITHOUT_EVIDENCE",
            "LOOKAHEAD_VIOLATION",
            "NAIVE_TIMESTAMP",
            "PREV_CLOSE_INVALID",
            "PUBLISHED_AFTER_AVAILABLE",
            "RETRIEVED_AFTER_INGESTED",
            "SPLIT_RATIO_INVALID",
            "SPLIT_RATIO_MISSING",
            "STRONG_ALIAS_WITHOUT_KEY",
            "SYMBOL_AMBIGUOUS",
            "SYMBOL_CHANGE_WITHOUT_EVIDENCE",
            "SYMBOL_HISTORY_DUPLICATE",
            "SYMBOL_UNKNOWN",
            "VERSION_IDENTITY_INSUFFICIENT",
            "WEAK_ALIAS_WITHOUT_SYMBOL",
        ),
    ),
    ErrorFamily(
        name="calendar",
        modules=("swingtrade.data.calendar",),
        meaning="artefato do calendário NYSE ausente, adulterado ou fora do horizonte congelado",
        action="regenerar/verificar `src/swingtrade/data/reference` e repetir a checagem",
        kind=ErrorKind.TECHNICAL,
        rerun_after_fix=True,
        requires_decision_change=False,
        codes=(
            "CALENDAR_ARTIFACT_HASH_MISMATCH",
            "CALENDAR_EMPTY",
            "CALENDAR_FACT_UNKNOWN",
            "CALENDAR_HORIZON_EXCEEDED",
            "CALENDAR_META_INVALID",
            "CALENDAR_VINTAGE_UNAVAILABLE",
            "INVALID_RANGE",
            "NOT_A_SESSION",
        ),
    ),
    ErrorFamily(
        name="scheduler",
        modules=("swingtrade.schedule.ledger", "swingtrade.schedule.engine"),
        meaning="ledger do scheduler recusou claim/tentativa/desfecho; at-most-once preservado",
        action="inspecionar `schedule_transitions`; não repetir etapa já reivindicada",
        kind=ErrorKind.TECHNICAL,
        rerun_after_fix=False,
        requires_decision_change=False,
        codes=(
            "ALREADY_CLAIMED",
            "ALREADY_TERMINAL",
            "ATTEMPT_ALREADY_STARTED",
            "ATTEMPT_OUTCOME_CONFLICT",
            "INVALID_TERMINAL",
            "SCHEDULE_INTEGRITY_ERROR",
            "SCHEDULER_NO_SLEEPER",
        ),
    ),
    ErrorFamily(
        name="storage",
        modules=("swingtrade.storage",),
        meaning="SQLite/Parquet/manifesto/ledger/CSV recusaram escrita ou verificação",
        action="inspecionar integridade/hashes; corrigir e repetir sem sobrescrever",
        kind=ErrorKind.TECHNICAL,
        rerun_after_fix=False,
        requires_decision_change=False,
        codes=(
            "ATOMIC_WRITE_UNSUPPORTED",
            "AVAILABILITY_NONMONOTONIC",
            "BUGFIX_DECISION_NOTE_INVALID",
            "CAMPAIGN_MODE_INVALID",
            "CAMPAIGN_MUST_START_DISABLED",
            "CSV_BOOL_INVALID",
            "CSV_COLUMN_COUNT",
            "CSV_FLOAT_INVALID",
            "CSV_HEADER_MISMATCH",
            "CSV_INT_INVALID",
            "CSV_NON_FINITE_FLOAT",
            "CSV_TABLE_UNKNOWN",
            "CSV_UNEXPECTED_NULL",
            "DATASET_FORK",
            "DATASET_UNKNOWN",
            "DATA_MANIFEST_REQUIRED",
            "DATA_QUALITY_INVALID",
            "EMPTY_PUBLICATION",
            "EVENT_SEVERITY_INVALID",
            "EVENT_TYPE_INVALID",
            "FIDELITY_INVALID",
            "MANIFEST_ALREADY_PUBLISHED",
            "MANIFEST_CONFLICT",
            "MANIFEST_DATASET_MISMATCH",
            "MANIFEST_HEAD_CONFLICT",
            "MANIFEST_INVALID",
            "MANIFEST_MISSING",
            "MANIFEST_NOT_FOUND",
            "NON_FINITE_METRIC",
            "N_TRADES_INVALID",
            "OOS_INSPECTED_INVALID",
            "PARQUET_SCHEMA_MISMATCH",
            "PARTITION_CONFLICT",
            "PARTITION_CORRUPT",
            "PARTITION_MISSING",
            "PUBLICATION_INTEGRITY_ERROR",
            "PUBLICATION_PLAN_MISMATCH",
            "RECORD_STATUS_INVALID",
            "RERUN_WITHOUT_PRIOR_RUN",
            "RUN_TYPE_INVALID",
            "SCHEMA_INCOMPLETE",
            "SCHEMA_MIGRATION_FAILED",
            "SCHEMA_MIGRATION_MISSING",
            "SCHEMA_NEWER_THAN_CODE",
            "SCHEMA_PARTIAL_OR_FOREIGN",
            "SEQUENCE_UNKNOWN",
            "SOURCE_VERSION_PAYLOAD_CONFLICT",
            "TRIAL_CLASS_INVALID",
            "VERSION_NOT_FOUND",
        ),
    ),
    ErrorFamily(
        name="cli",
        modules=("swingtrade.cli",),
        meaning="comando da CLI falhou por pré-condição local (arquivo/diretório ausente)",
        action="corrigir caminho/argumento e repetir",
        kind=ErrorKind.TECHNICAL,
        rerun_after_fix=True,
        requires_decision_change=False,
        codes=("CLI_ERROR", "DB_NOT_FOUND", "ROOT_NOT_FOUND"),
    ),
    ErrorFamily(
        name="state",
        modules=("swingtrade.status",),
        meaning="project_state.yaml incompleto, ambíguo ou incoerente com arquivos/testes/decisões",
        action="corrigir o estado declarado; não inferir milestone/bloqueio ausente",
        kind=ErrorKind.TECHNICAL,
        rerun_after_fix=True,
        requires_decision_change=False,
        codes=(
            "STATE_EMPTY_TEST_GROUP",
            "STATE_INCOMPLETE",
            "STATE_LAST_NOT_PASS",
            "STATE_MILESTONE_SET_MISMATCH",
            "STATE_MISSING_PATH",
            "STATE_NEXT_INCONSISTENT",
            "STATE_ORDER_MISMATCH",
            "STATE_STATUS_ORDER",
            "STATE_TEST_GAP_UNEXPLAINED",
            "STATE_UNKNOWN_MARKER",
            "STATE_UNKNOWN_REFERENCE",
            "STATE_UNREADABLE",
            "STATE_VERSION_MISMATCH",
        ),
    ),
    ErrorFamily(
        name="catalog",
        modules=("swingtrade.error_catalog",),
        meaning="o próprio catálogo de erros foi consultado com código desconhecido",
        action="adicionar o código ao catálogo ou reutilizar um código existente",
        kind=ErrorKind.TECHNICAL,
        rerun_after_fix=True,
        requires_decision_change=False,
        codes=("ERROR_CODE_UNKNOWN",),
    ),
)


@dataclass(frozen=True, slots=True)
class ErrorCodeSpec:
    code: str
    family: str
    modules: tuple[str, ...]
    meaning: str
    action: str
    kind: ErrorKind
    rerun_after_fix: bool
    requires_decision_change: bool


@dataclass(frozen=True, slots=True)
class _Override:
    kind: ErrorKind | None = None
    action: str | None = None
    rerun_after_fix: bool | None = None
    requires_decision_change: bool | None = None


# Exceções pontuais: mesmo código, comportamento diferente do padrão da família.
_OVERRIDES: dict[str, _Override] = {
    "EXECUTION_CAMPAIGN_DISABLED": _Override(
        action="estado esperado no M0: campanha desabilitada; ativação exige aprovação humana",
        rerun_after_fix=False,
    ),
    "EXECUTION_STRATEGY_ORDERS_DISABLED": _Override(
        action="estado esperado no M0: ordens da estratégia desabilitadas",
        rerun_after_fix=False,
    ),
    "EXECUTION_CONTROLLED_TEST_NOT_AUTHORIZED": _Override(
        kind=ErrorKind.HUMAN_BLOCK,
        action="M2b exige autorização humana específica para a ordem controlada",
        requires_decision_change=True,
    ),
    "LOCKBOX_NOT_AUTHORIZED": _Override(
        kind=ErrorKind.HUMAN_BLOCK,
        action="lockbox exige freeze e auditoria de contaminação aprovados (B-009)",
        requires_decision_change=True,
    ),
    "LOOKAHEAD_VIOLATION": _Override(
        requires_decision_change=True,
        action="interromper o run e revisar PIT/look-ahead antes de qualquer repetição",
    ),
    "PUBLISHED_AFTER_AVAILABLE": _Override(requires_decision_change=True),
    "RETRIEVED_AFTER_INGESTED": _Override(requires_decision_change=True),
    "CALENDAR_VINTAGE_UNAVAILABLE": _Override(
        kind=ErrorKind.HUMAN_BLOCK,
        action="falta evidência de disponibilidade do calendário; registrar limitação",
    ),
    "CALENDAR_FACT_UNKNOWN": _Override(kind=ErrorKind.HUMAN_BLOCK),
    "PARTITION_CORRUPT": _Override(
        action="arquivo não corresponde ao hash registrado: investigar antes de republicar"
    ),
    "PUBLICATION_INTEGRITY_ERROR": _Override(
        action="não republicar às cegas: reconciliar manifesto, ledger e arquivos"
    ),
    "SCHEMA_NEWER_THAN_CODE": _Override(
        action="banco mais novo que o código: atualizar o código, nunca rebaixar o banco",
        requires_decision_change=True,
    ),
    "ERROR_CODE_UNKNOWN": _Override(
        action="adicionar o código ao catálogo antes de usá-lo em teste/relatório"
    ),
    "ALPACA_CREDENTIALS_MISSING": _Override(
        kind=ErrorKind.HUMAN_BLOCK,
        action="inserir ALPACA_PAPER_KEY_ID/SECRET_KEY no arquivo protegido do host",
    ),
    "ALPACA_ENDPOINT_NOT_PAPER": _Override(kind=ErrorKind.GUARDRAIL, rerun_after_fix=False),
    "PROVIDER_USAGE_INVALID": _Override(
        kind=ErrorKind.TECHNICAL,
        requires_decision_change=False,
        action="corrigir o payload de uso do provedor e repetir",
    ),
    "PROVIDER_LIMITS_INVALID": _Override(
        kind=ErrorKind.TECHNICAL,
        requires_decision_change=False,
        action="corrigir os limites/evidência informados e repetir",
    ),
    "PROVIDER_LIMIT_EXCEEDED": _Override(
        kind=ErrorKind.TECHNICAL,
        requires_decision_change=False,
        action="limite excedido: reduzir demanda ou aguardar a janela; nunca girar contas",
    ),
}


def _build_catalog() -> dict[str, ErrorCodeSpec]:
    catalog: dict[str, ErrorCodeSpec] = {}
    for family in FAMILIES:
        for code in family.codes:
            if code in catalog:
                raise CatalogError(f"código duplicado entre famílias: {code}")
            override = _OVERRIDES.get(code, _Override())
            catalog[code] = ErrorCodeSpec(
                code=code,
                family=family.name,
                modules=family.modules,
                meaning=family.meaning,
                action=override.action or family.action,
                kind=override.kind or family.kind,
                rerun_after_fix=(
                    family.rerun_after_fix
                    if override.rerun_after_fix is None
                    else override.rerun_after_fix
                ),
                requires_decision_change=(
                    family.requires_decision_change
                    if override.requires_decision_change is None
                    else override.requires_decision_change
                ),
            )
    duplicated = sorted(set(_OVERRIDES) - set(catalog))
    if duplicated:
        raise CatalogError(f"override para código inexistente: {', '.join(duplicated)}")
    return dict(sorted(catalog.items()))


CATALOG: dict[str, ErrorCodeSpec] = _build_catalog()
CODES: tuple[str, ...] = tuple(CATALOG)


def lookup(code: str) -> ErrorCodeSpec:
    """Devolve a especificação do código; código fora do catálogo falha explícito."""
    try:
        return CATALOG[code]
    except KeyError as exc:
        raise CatalogError(f"código fora do catálogo: {code}") from exc


def _spec_payload(spec: ErrorCodeSpec) -> dict[str, object]:
    return {
        "code": spec.code,
        "family": spec.family,
        "modules": list(spec.modules),
        "meaning": spec.meaning,
        "action": spec.action,
        "kind": str(spec.kind),
        "technical": spec.kind is ErrorKind.TECHNICAL,
        "human_block": spec.kind is ErrorKind.HUMAN_BLOCK,
        "rerun_after_fix": spec.rerun_after_fix,
        "requires_decision_change": spec.requires_decision_change,
    }


def catalog_payload(code: str | None = None) -> dict[str, object]:
    """Payload JSON determinístico do catálogo (ou de um código específico)."""
    if code is not None:
        return {"status": "OK", "spec": _spec_payload(lookup(code))}
    return {
        "status": "OK",
        "codes": len(CATALOG),
        "families": [
            {
                "name": family.name,
                "modules": list(family.modules),
                "meaning": family.meaning,
                "action": family.action,
                "kind": str(family.kind),
                "rerun_after_fix": family.rerun_after_fix,
                "requires_decision_change": family.requires_decision_change,
                "codes": list(family.codes),
            }
            for family in FAMILIES
        ],
    }
