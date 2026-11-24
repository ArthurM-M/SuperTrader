from __future__ import annotations

import sqlite3
from datetime import UTC, date, datetime

import pytest

from swingtrade.data.instruments import (
    InstrumentError,
    add_link,
    list_instruments,
    record_symbol_change,
    register_observation,
    resolve_symbol,
    split_identity,
    symbol_for,
)

NOW = datetime(2026, 1, 5, 12, 0, tzinfo=UTC)
S1 = date(2026, 1, 2)
S2 = date(2026, 2, 2)
S3 = date(2026, 3, 2)


def _observe(
    conn: sqlite3.Connection,
    *,
    source: str,
    symbol: str,
    session: date,
    key: str | None = None,
) -> str:
    return register_observation(
        conn,
        source=source,
        symbol=symbol,
        session=session,
        created_at=NOW,
        created_by="test",
        source_instrument_key=key,
    )


def test_reimport_is_idempotent_for_same_source_symbol(conn: sqlite3.Connection) -> None:
    first = _observe(conn, source="prov_a", symbol="AAPL", session=S1)
    second = _observe(conn, source="prov_a", symbol="AAPL", session=S2)
    assert first == second
    assert len(list_instruments(conn)) == 1


def test_strong_key_reuses_identity_across_symbols(conn: sqlite3.Connection) -> None:
    first = _observe(conn, source="prov_a", symbol="FB", session=S1, key="asset-42")
    second = _observe(conn, source="prov_a", symbol="META", session=S2, key="asset-42")
    assert first == second
    assert len(list_instruments(conn)) == 1


def test_same_ticker_across_sources_is_not_merged(conn: sqlite3.Connection) -> None:
    alpha = _observe(conn, source="prov_a", symbol="XYZ", session=S1)
    beta = _observe(conn, source="prov_b", symbol="XYZ", session=S1)
    assert alpha != beta
    assert resolve_symbol(conn, symbol="XYZ", session=S1, source="prov_a") == alpha
    assert resolve_symbol(conn, symbol="XYZ", session=S1, source="prov_b") == beta
    with pytest.raises(InstrumentError) as exc_info:
        resolve_symbol(conn, symbol="XYZ", session=S1)
    assert exc_info.value.code == "SYMBOL_AMBIGUOUS"


def test_same_entity_link_unifies_resolution(conn: sqlite3.Connection) -> None:
    alpha = _observe(conn, source="prov_a", symbol="XYZ", session=S1)
    beta = _observe(conn, source="prov_b", symbol="XYZ", session=S1)
    add_link(
        conn,
        link_type="SAME_ENTITY",
        from_id=beta,
        to_id=alpha,
        evidence_ref="official:merger-notice-2026",
        created_at=NOW,
    )
    assert resolve_symbol(conn, symbol="XYZ", session=S1) == alpha


def test_successor_link_never_merges_identities(conn: sqlite3.Connection) -> None:
    old = _observe(conn, source="prov_a", symbol="AAA", session=S1)
    new = _observe(conn, source="prov_a", symbol="BBB", session=S2)
    add_link(
        conn,
        link_type="SUCCESSOR_OF",
        from_id=new,
        to_id=old,
        evidence_ref="official:succession-2026",
        created_at=NOW,
    )
    assert resolve_symbol(conn, symbol="AAA", session=S2, source="prov_a") == old
    assert resolve_symbol(conn, symbol="BBB", session=S2, source="prov_a") == new
    assert len(list_instruments(conn)) == 2


def test_links_require_evidence_and_reject_self_reference(conn: sqlite3.Connection) -> None:
    only = _observe(conn, source="prov_a", symbol="AAA", session=S1)
    with pytest.raises(InstrumentError) as exc_info:
        add_link(
            conn,
            link_type="SAME_ENTITY",
            from_id=only,
            to_id=only,
            evidence_ref="x",
            created_at=NOW,
        )
    assert exc_info.value.code == "LINK_SELF_REFERENCE"
    with pytest.raises(InstrumentError) as exc_info:
        add_link(
            conn,
            link_type="SAME_ENTITY",
            from_id=only,
            to_id="ins_other",
            evidence_ref="   ",
            created_at=NOW,
        )
    assert exc_info.value.code == "LINK_WITHOUT_EVIDENCE"


def test_symbol_change_keeps_identity(conn: sqlite3.Connection) -> None:
    instrument = _observe(conn, source="prov_a", symbol="OLD", session=S1)
    record_symbol_change(
        conn,
        instrument_id=instrument,
        source="prov_a",
        new_symbol="NEW",
        session=S2,
        evidence_ref="official:ticker-change-2026",
    )
    assert resolve_symbol(conn, symbol="NEW", session=S2, source="prov_a") == instrument
    assert symbol_for(conn, instrument_id=instrument, session=S2, source="prov_a") == "NEW"
    assert symbol_for(conn, instrument_id=instrument, session=S1, source="prov_a") == "OLD"


def test_ticker_reuse_requires_evidence_and_creates_new_identity(
    conn: sqlite3.Connection,
) -> None:
    with pytest.raises(InstrumentError) as exc_info:
        split_identity(
            conn,
            source="prov_a",
            symbol="XYZ",
            session=S3,
            evidence_ref="",
            created_at=NOW,
            created_by="test",
        )
    assert exc_info.value.code == "IDENTITY_SPLIT_WITHOUT_EVIDENCE"

    first = _observe(conn, source="prov_a", symbol="XYZ", session=S1)
    second = split_identity(
        conn,
        source="prov_a",
        symbol="XYZ",
        session=S3,
        evidence_ref="official:delisting-and-reuse",
        created_at=NOW,
        created_by="test",
    )
    assert first != second
    assert resolve_symbol(conn, symbol="XYZ", session=S2, source="prov_a") == first
    assert resolve_symbol(conn, symbol="XYZ", session=S3, source="prov_a") == second


def test_master_tables_are_append_only(conn: sqlite3.Connection) -> None:
    instrument = _observe(conn, source="prov_a", symbol="AAA", session=S1)
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE instruments SET created_by = 'x'")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("DELETE FROM instruments")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE instrument_aliases SET source = 'other'")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute("UPDATE symbol_history SET symbol = 'ZZZ'")
    assert instrument
