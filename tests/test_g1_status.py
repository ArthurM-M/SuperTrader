from __future__ import annotations

import pytest

from swingtrade.core.gates import G1Status, G1StatusError, parse_g1_status


def test_exactly_five_statuses() -> None:
    assert set(G1Status) == {
        G1Status.PASS,
        G1Status.PASS_EXPLORATORY,
        G1Status.NOT_PROVEN,
        G1Status.FAIL,
        G1Status.INCONCLUSIVE,
    }


@pytest.mark.parametrize("status", list(G1Status))
def test_parse_roundtrip(status: G1Status) -> None:
    assert parse_g1_status(status.value) is status


def test_unknown_status_rejected() -> None:
    with pytest.raises(G1StatusError):
        parse_g1_status("PASS_WITH_RESERVATIONS")
