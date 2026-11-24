from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest

from swingtrade.data.pit import (
    PitError,
    PitVersion,
    RecordStatus,
    logical_key_hash,
    select_effective,
    select_known,
    select_known_not_effective,
)

T0 = datetime(2026, 1, 5, 12, 0, tzinfo=UTC)
T1 = T0 + timedelta(days=1)
T2 = T0 + timedelta(days=2)
SESSION = date(2026, 1, 20)
KEY_A = {"dataset": "corporate_actions", "instrument_id": "ins_1", "action": "SPLIT"}
KEY_B = {"dataset": "corporate_actions", "instrument_id": "ins_2", "action": "SPLIT"}


def _version(
    key: str,
    version_key: str,
    available_at: datetime,
    *,
    logical: dict[str, str] | None = None,
    status: RecordStatus = RecordStatus.ACTIVE,
    cancels: str | None = None,
    effective_session: date = date(2026, 1, 2),
) -> PitVersion:
    return PitVersion(
        version_key=version_key,
        logical_key_hash=logical_key_hash(logical or KEY_A),
        available_at=available_at,
        effective_session=effective_session,
        status=status,
        cancels_version_key=cancels,
    )


def test_cancellation_applies_only_after_it_is_known() -> None:
    target = _version("vk-v1", "vk-v1", T0)
    cancellation = _version(
        "vk-cancel", "vk-cancel", T1, status=RecordStatus.CANCELLED, cancels="vk-v1"
    )

    before = select_effective([target, cancellation], T0 + timedelta(hours=1), session=SESSION)
    assert before.version_key == "vk-v1"

    with pytest.raises(PitError) as exc_info:
        select_effective([target, cancellation], T1, session=SESSION)
    assert exc_info.value.code == "NOT_EFFECTIVE"

    assert select_known([target, cancellation], T0 + timedelta(hours=1)).version_key == "vk-v1"
    assert select_known([target, cancellation], T1).version_key == "vk-cancel"


def test_historical_query_before_cancellation_is_unchanged() -> None:
    target = _version("vk-v1", "vk-v1", T0)
    cancellation = _version(
        "vk-cancel", "vk-cancel", T1, status=RecordStatus.CANCELLED, cancels="vk-v1"
    )
    earlier = T0 + timedelta(hours=2)

    assert select_effective([target, cancellation], earlier, session=SESSION).version_key == "vk-v1"
    assert select_known([target, cancellation], earlier).version_key == "vk-v1"
    assert select_known_not_effective([target, cancellation], earlier, session=SESSION) == ()


def test_cancellation_does_not_remove_independent_versions() -> None:
    target = _version("vk-v1", "vk-v1", T0)
    cancellation = _version(
        "vk-cancel", "vk-cancel", T1, status=RecordStatus.CANCELLED, cancels="vk-v1"
    )
    independent = _version("vk-b", "vk-b", T0, logical=KEY_B)

    with pytest.raises(PitError):
        select_effective([target, cancellation], T2, session=SESSION)
    kept = select_effective([independent], T2, session=SESSION)
    assert kept.version_key == "vk-b"
    assert independent.logical_key_hash != target.logical_key_hash


def test_cancelling_one_version_preserves_the_other() -> None:
    first = _version("vk-v1", "vk-v1", T0)
    second = _version("vk-v2", "vk-v2", T0 + timedelta(hours=2))
    cancellation = _version(
        "vk-cancel", "vk-cancel", T1, status=RecordStatus.CANCELLED, cancels="vk-v1"
    )
    chosen = select_effective([first, second, cancellation], T2, session=SESSION)
    assert chosen.version_key == "vk-v2"


def test_known_not_effective_lists_target_and_cancellation() -> None:
    target = _version("vk-v1", "vk-v1", T0)
    cancellation = _version(
        "vk-cancel", "vk-cancel", T1, status=RecordStatus.CANCELLED, cancels="vk-v1"
    )
    pending = select_known_not_effective([target, cancellation], T2, session=SESSION)
    assert {item.version_key for item in pending} == {"vk-v1", "vk-cancel"}


def test_unknown_target_fails_explicitly() -> None:
    cancellation = _version(
        "vk-cancel", "vk-cancel", T1, status=RecordStatus.CANCELLED, cancels="ghost"
    )
    with pytest.raises(PitError) as exc_info:
        select_effective([cancellation], T2, session=SESSION)
    assert exc_info.value.code == "CANCEL_TARGET_UNKNOWN"


def test_self_cancellation_fails_explicitly() -> None:
    cancellation = _version(
        "vk-cancel", "vk-cancel", T1, status=RecordStatus.CANCELLED, cancels="vk-cancel"
    )
    with pytest.raises(PitError) as exc_info:
        select_effective([cancellation], T2, session=SESSION)
    assert exc_info.value.code == "CANCEL_TARGET_SELF"


def test_cross_key_cancellation_fails_explicitly() -> None:
    foreign = _version("vk-b", "vk-b", T0, logical=KEY_B)
    cancellation = _version(
        "vk-cancel", "vk-cancel", T1, status=RecordStatus.CANCELLED, cancels="vk-b"
    )
    with pytest.raises(PitError) as exc_info:
        select_effective([foreign, cancellation], T2, session=SESSION)
    assert exc_info.value.code == "CANCEL_TARGET_MISMATCH"


def test_active_version_cannot_declare_cancellation() -> None:
    target = _version("vk-v1", "vk-v1", T0)
    inconsistent = _version("vk-bad", "vk-bad", T1, cancels="vk-v1")
    with pytest.raises(PitError) as exc_info:
        select_effective([target, inconsistent], T2, session=SESSION)
    assert exc_info.value.code == "CANCEL_STATUS_INCONSISTENT"
