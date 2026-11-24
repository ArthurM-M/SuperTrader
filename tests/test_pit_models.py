from __future__ import annotations

from datetime import UTC, date, datetime, timedelta

import pytest

from swingtrade.data.pit import (
    AUTHORITATIVE_SEMANTICS,
    PitError,
    PitVersion,
    RecordStatus,
    assert_no_lookahead,
    ensure_utc,
    logical_key_hash,
    select_effective,
    select_known,
    select_known_not_effective,
    validate_envelope,
    version_key,
)

T0 = datetime(2026, 1, 5, 12, 0, tzinfo=UTC)
LOGICAL_KEY = {"dataset": "corporate_actions", "instrument_id": "ins_1", "action": "SPLIT"}


def _version(
    key: str,
    available_at: datetime,
    *,
    effective_at: datetime | None = None,
    session: date | None = None,
    status: RecordStatus = RecordStatus.ACTIVE,
) -> PitVersion:
    return PitVersion(
        version_key=key,
        logical_key_hash=logical_key_hash(LOGICAL_KEY),
        available_at=available_at,
        effective_at=effective_at,
        effective_session=session,
        status=status,
    )


def test_logical_key_hash_is_stable_and_order_independent() -> None:
    reordered = dict(reversed(list(LOGICAL_KEY.items())))
    assert logical_key_hash(LOGICAL_KEY) == logical_key_hash(reordered)


def test_authoritative_version_key_ignores_payload_but_requires_source_id() -> None:
    first = version_key(
        logical_key=LOGICAL_KEY,
        source="provider",
        semantics=AUTHORITATIVE_SEMANTICS,
        source_version_id="v1",
        payload_sha256="a" * 64,
    )
    second = version_key(
        logical_key=LOGICAL_KEY,
        source="provider",
        semantics=AUTHORITATIVE_SEMANTICS,
        source_version_id="v1",
        payload_sha256="b" * 64,
    )
    assert first == second
    with pytest.raises(PitError) as exc_info:
        version_key(
            logical_key=LOGICAL_KEY,
            source="provider",
            semantics=AUTHORITATIVE_SEMANTICS,
            payload_sha256="a" * 64,
            available_at=T0,
            retrieved_at=T0,
        )
    assert exc_info.value.code == "VERSION_IDENTITY_INSUFFICIENT"


def test_opaque_version_key_requires_snapshot_or_temporal_evidence() -> None:
    with pytest.raises(PitError) as exc_info:
        version_key(logical_key=LOGICAL_KEY, source="provider", payload_sha256="a" * 64)
    assert exc_info.value.code == "VERSION_IDENTITY_INSUFFICIENT"

    first = version_key(
        logical_key=LOGICAL_KEY,
        source="provider",
        payload_sha256="a" * 64,
        available_at=T0,
        retrieved_at=T0,
    )
    same = version_key(
        logical_key=LOGICAL_KEY,
        source="provider",
        payload_sha256="a" * 64,
        available_at=T0,
        retrieved_at=T0,
    )
    later = version_key(
        logical_key=LOGICAL_KEY,
        source="provider",
        payload_sha256="a" * 64,
        available_at=T0 + timedelta(days=1),
        retrieved_at=T0,
    )
    assert first == same
    assert first != later


def test_naive_timestamps_and_envelope_are_rejected() -> None:
    with pytest.raises(PitError):
        ensure_utc(datetime(2026, 1, 5), field="t")
    with pytest.raises(PitError) as exc_info:
        validate_envelope(available_at=T0, ingested_at=T0, published_at=T0 + timedelta(hours=1))
    assert exc_info.value.code == "PUBLISHED_AFTER_AVAILABLE"
    with pytest.raises(PitError) as exc_info:
        validate_envelope(available_at=T0, ingested_at=T0, retrieved_at=T0 + timedelta(hours=1))
    assert exc_info.value.code == "RETRIEVED_AFTER_INGESTED"


def test_known_as_of_never_returns_future_and_fails_on_conflict() -> None:
    older = _version("v1", T0)
    newer = _version("v2", T0 + timedelta(days=1))
    assert select_known((older, newer), T0).version_key == "v1"
    with pytest.raises(PitError) as exc_info:
        select_known((older, newer), T0 - timedelta(days=1))
    assert exc_info.value.code == "NOT_KNOWN"

    conflicting = [_version("a", T0), _version("b", T0)]
    with pytest.raises(PitError) as exc_info:
        select_known(conflicting, T0)
    assert exc_info.value.code == "AMBIGUOUS_VERSION"


def test_known_as_of_ignores_effective_at() -> None:
    announced = _version("v2", T0, effective_at=T0 + timedelta(days=30))
    assert select_known((announced,), T0).version_key == "v2"


def test_effective_as_of_preserves_value_in_force_for_future_revision() -> None:
    in_force = _version("v1", T0, session=date(2026, 1, 2))
    future = _version("v2", T0 + timedelta(days=1), session=date(2026, 2, 2))
    chosen = select_effective((in_force, future), T0 + timedelta(days=2), session=date(2026, 1, 20))
    assert chosen.version_key == "v1"

    after = select_effective((in_force, future), T0 + timedelta(days=40), session=date(2026, 2, 5))
    assert after.version_key == "v2"


def test_effective_as_of_filters_cancellations_and_empty_state() -> None:
    cancelled = _version("v1", T0, session=date(2026, 1, 2), status=RecordStatus.CANCELLED)
    with pytest.raises(PitError) as exc_info:
        select_effective((cancelled,), T0 + timedelta(days=1), session=date(2026, 1, 20))
    assert exc_info.value.code == "NOT_EFFECTIVE"

    active = _version("v2", T0, session=date(2026, 1, 2))
    assert select_effective((cancelled, active), T0, session=date(2026, 1, 20)).version_key == "v2"


def test_effective_as_of_conflict_is_ambiguous_not_arbitrary() -> None:
    left = _version("a", T0, session=date(2026, 1, 2))
    right = _version("b", T0, session=date(2026, 1, 2))
    with pytest.raises(PitError) as exc_info:
        select_effective((left, right), T0, session=date(2026, 1, 20))
    assert exc_info.value.code == "AMBIGUOUS_VERSION"


def test_known_not_effective_exposes_future_and_cancelled() -> None:
    future = _version("future", T0, session=date(2026, 3, 2))
    cancelled = _version("cancelled", T0, session=date(2026, 1, 2), status=RecordStatus.CANCELLED)
    in_force = _version("now", T0, session=date(2026, 1, 2))
    pending = select_known_not_effective(
        (future, cancelled, in_force), T0, session=date(2026, 1, 20)
    )
    assert {item.version_key for item in pending} == {"future", "cancelled"}


def test_lookahead_guard_rejects_future_rows() -> None:
    assert_no_lookahead((_version("v1", T0),), T0)
    with pytest.raises(PitError) as exc_info:
        assert_no_lookahead((_version("v2", T0 + timedelta(seconds=1)),), T0)
    assert exc_info.value.code == "LOOKAHEAD_VIOLATION"


def test_opaque_version_keys_do_not_determine_order() -> None:
    lexicographically_first = _version("aaa", T0)
    lexicographically_last = _version("zzz", T0 + timedelta(days=1))

    assert select_known((lexicographically_last, lexicographically_first), T0).version_key == (
        "aaa"
    )
    assert (
        select_known(
            (lexicographically_last, lexicographically_first), T0 + timedelta(days=2)
        ).version_key
        == "zzz"
    )
    with pytest.raises(PitError) as exc_info:
        select_known((_version("aaa", T0), _version("zzz", T0)), T0)
    assert exc_info.value.code == "AMBIGUOUS_VERSION"
