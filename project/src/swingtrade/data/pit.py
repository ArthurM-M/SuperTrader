"""Modelos point-in-time e regras de seleção de versão (D-035).

Princípios:

- `available_at` descreve a disponibilidade daquela versão específica;
- `known_as_of(t)` responde apenas "o que podia ser conhecido em t";
- `effective_as_of(t)` filtra conhecimento, efetividade e cancelamentos
  **antes** de selecionar a versão efetiva mais recente, preservando o valor
  vigente quando a revisão mais nova só terá efeito no futuro;
- empate conflitante na mesma disponibilidade falha por ambiguidade; nunca há
  vencedor arbitrário por ingestão ou hash de conteúdo.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from enum import StrEnum
from typing import Any

AUTHORITATIVE_SEMANTICS = "authoritative"
OPAQUE_SEMANTICS = "opaque"


class PitError(Exception):
    def __init__(self, code: str, message: str) -> None:
        self.code = code
        self.message = message
        super().__init__(f"{code}: {message}")


class RecordStatus(StrEnum):
    ACTIVE = "ACTIVE"
    CANCELLED = "CANCELLED"


class AvailabilityEvidence(StrEnum):
    SOURCE_PUBLICATION = "EXCHANGE_PUBLICATION"
    OBSERVED_SNAPSHOT = "OBSERVED_SNAPSHOT"
    LIBRARY_DATA = "LIBRARY_DATA"
    NONE = "NONE"


@dataclass(frozen=True, slots=True)
class PitVersion:
    """Metadados mínimos de uma versão lógica para as consultas `as_of`."""

    version_key: str
    logical_key_hash: str
    available_at: datetime
    effective_at: datetime | None = None
    effective_session: date | None = None
    status: RecordStatus = RecordStatus.ACTIVE
    cancels_version_key: str | None = None


def canonical_json(payload: Mapping[str, Any]) -> str:
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
        default=str,
    )


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def logical_key_hash(logical_key: Mapping[str, Any]) -> str:
    """Identidade estável da chave lógica (sem conteúdo nem disponibilidade)."""
    if not logical_key:
        raise PitError("EMPTY_LOGICAL_KEY", "logical_key não pode ser vazio")
    return sha256_text(canonical_json(logical_key))


def ensure_utc(moment: datetime, *, field: str) -> datetime:
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise PitError("NAIVE_TIMESTAMP", f"{field} deve ser timezone-aware")
    return moment.astimezone(UTC)


def iso_utc(moment: datetime) -> str:
    return ensure_utc(moment, field="timestamp").isoformat(timespec="microseconds")


def validate_envelope(
    *,
    available_at: datetime,
    ingested_at: datetime,
    published_at: datetime | None = None,
    retrieved_at: datetime | None = None,
) -> None:
    available = ensure_utc(available_at, field="available_at")
    ingested = ensure_utc(ingested_at, field="ingested_at")
    if published_at is not None:
        published = ensure_utc(published_at, field="published_at")
        if published > available:
            raise PitError("PUBLISHED_AFTER_AVAILABLE", "published_at posterior a available_at")
    if retrieved_at is not None:
        retrieved = ensure_utc(retrieved_at, field="retrieved_at")
        if retrieved > ingested:
            raise PitError("RETRIEVED_AFTER_INGESTED", "retrieved_at posterior a ingested_at")


def version_key(
    *,
    logical_key: Mapping[str, Any],
    source: str,
    payload_sha256: str,
    source_version_id: str | None = None,
    source_record_id: str | None = None,
    available_at: datetime | None = None,
    retrieved_at: datetime | None = None,
    snapshot_evidence_hash: str | None = None,
    semantics: str = OPAQUE_SEMANTICS,
) -> str:
    """Chave determinística de uma versão lógica.

    Com `source_version_id` autoritativo a identidade vem da fonte. Sem ele,
    exige evidência de snapshot ou temporal suficiente; caso contrário falha
    fechado em vez de inventar identidade.
    """
    key_hash = logical_key_hash(logical_key)
    if semantics == AUTHORITATIVE_SEMANTICS:
        if not source_version_id:
            raise PitError(
                "VERSION_IDENTITY_INSUFFICIENT",
                "semântica autoritativa exige source_version_id da fonte",
            )
        return sha256_text(canonical_json({"k": key_hash, "s": source, "v": source_version_id}))

    has_snapshot = bool(snapshot_evidence_hash)
    has_temporal = available_at is not None and retrieved_at is not None
    if not has_snapshot and not has_temporal:
        raise PitError(
            "VERSION_IDENTITY_INSUFFICIENT",
            "sem source_version_id autoritativo e sem evidência de snapshot/temporal",
        )

    payload = {
        "k": key_hash,
        "s": source,
        "r": source_record_id or "",
        "a": iso_utc(available_at) if available_at is not None else "",
        "t": iso_utc(retrieved_at) if retrieved_at is not None else "",
        "e": snapshot_evidence_hash or "",
        "p": payload_sha256,
    }
    return sha256_text(canonical_json(payload))


def assert_no_lookahead(versions: Iterable[PitVersion], t: datetime) -> None:
    moment = ensure_utc(t, field="t")
    for version in versions:
        if ensure_utc(version.available_at, field="available_at") > moment:
            raise PitError(
                "LOOKAHEAD_VIOLATION",
                f"versão {version.version_key[:12]} disponível após t",
            )


def _is_effective(version: PitVersion, t: datetime, session: date | None) -> bool:
    if version.effective_session is not None:
        if session is not None:
            return version.effective_session <= session
        if version.effective_at is not None:
            return ensure_utc(version.effective_at, field="effective_at") <= t
        return False
    if version.effective_at is not None:
        return ensure_utc(version.effective_at, field="effective_at") <= t
    return True


def _pick_latest(candidates: list[PitVersion], *, error_code: str, message: str) -> PitVersion:
    if not candidates:
        raise PitError(error_code, message)
    latest = max(ensure_utc(v.available_at, field="available_at") for v in candidates)
    winners = [v for v in candidates if ensure_utc(v.available_at, field="available_at") == latest]
    distinct = {v.version_key for v in winners}
    if len(distinct) > 1:
        raise PitError(
            "AMBIGUOUS_VERSION",
            "versões conflitantes com a mesma disponibilidade e sem precedência demonstrável",
        )
    return winners[0]


def select_known(versions: Iterable[PitVersion], t: datetime) -> PitVersion:
    """Versão mais recente conhecida em `t`, sem filtro de efetividade."""
    moment = ensure_utc(t, field="t")
    visible = [v for v in versions if ensure_utc(v.available_at, field="available_at") <= moment]
    return _pick_latest(visible, error_code="NOT_KNOWN", message="nenhuma versão conhecida em t")


def validate_cancellations(versions: Iterable[PitVersion]) -> None:
    """Valida cancelamentos direcionados antes de qualquer seleção.

    Falha fechado quando a referência é inexistente, aponta para a própria
    versão, atravessa chaves lógicas distintas ou quando uma versão ativa
    declara cancelamento (estado inconsistente).
    """
    items = list(versions)
    by_key = {version.version_key: version for version in items}
    for version in items:
        target = version.cancels_version_key
        if not target:
            continue
        if version.status is not RecordStatus.CANCELLED:
            raise PitError(
                "CANCEL_STATUS_INCONSISTENT",
                "apenas versões CANCELLED podem declarar cancels_version_key",
            )
        if target == version.version_key:
            raise PitError("CANCEL_TARGET_SELF", "versão não pode cancelar a si mesma")
        target_version = by_key.get(target)
        if target_version is None:
            raise PitError("CANCEL_TARGET_UNKNOWN", "cancelamento aponta para versão inexistente")
        if target_version.logical_key_hash != version.logical_key_hash:
            raise PitError(
                "CANCEL_TARGET_MISMATCH",
                "cancelamento atravessa chaves lógicas distintas",
            )


def _cancelled_keys(visible: list[PitVersion]) -> set[str]:
    return {
        version.cancels_version_key
        for version in visible
        if version.status is RecordStatus.CANCELLED and version.cancels_version_key
    }


def select_effective(
    versions: Iterable[PitVersion],
    t: datetime,
    *,
    session: date | None = None,
) -> PitVersion:
    """Versão efetiva em `t` (filtros antes da seleção, conforme D-035).

    Cancelamentos conhecidos removem apenas a versão atingida; versões
    independentes e consultas anteriores ao conhecimento do cancelamento
    permanecem inalteradas.
    """
    items = list(versions)
    validate_cancellations(items)
    moment = ensure_utc(t, field="t")
    visible = [v for v in items if ensure_utc(v.available_at, field="available_at") <= moment]
    cancelled = _cancelled_keys(visible)
    active = [
        v
        for v in visible
        if v.status is RecordStatus.ACTIVE
        and v.version_key not in cancelled
        and _is_effective(v, moment, session)
    ]
    return _pick_latest(
        active,
        error_code="NOT_EFFECTIVE",
        message="nenhuma versão conhecida, ativa e efetiva em t",
    )


def select_known_not_effective(
    versions: Iterable[PitVersion],
    t: datetime,
    *,
    session: date | None = None,
) -> tuple[PitVersion, ...]:
    """Revisões conhecidas que ainda não são efetivas, canceladas ou atingidas."""
    items = list(versions)
    validate_cancellations(items)
    moment = ensure_utc(t, field="t")
    visible = [v for v in items if ensure_utc(v.available_at, field="available_at") <= moment]
    cancelled = _cancelled_keys(visible)
    pending = [
        v
        for v in visible
        if v.status is RecordStatus.CANCELLED
        or v.version_key in cancelled
        or not _is_effective(v, moment, session)
    ]
    return tuple(sorted(pending, key=lambda v: (v.available_at, v.version_key)))
