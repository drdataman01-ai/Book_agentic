"""The reservation system's holds and back-pressure, and the case store's ownership."""
from datetime import timedelta

import pytest

from coral import clock
from coral.reservations import Reservations
from coral.store import CaseStore, Conflict
from coral.case import DisruptionCase


@pytest.fixture
def res():
    clock.set_now(clock.STORM)
    return Reservations(per_minute=100)


def a_flight(res, dest="MAD"):
    return res.options(dest, 1, "economy")["options"][0]["flight"]


def test_a_hold_is_idempotent_per_case(res):
    f = a_flight(res)
    first, again = res.hold_seats("C1", f, "economy", 1), res.hold_seats("C1", f, "economy", 1)
    assert again["existing"] and again["hold_id"] == first["hold_id"]


def test_reissue_needs_a_live_hold(res):
    h = res.hold_seats("C1", a_flight(res), "economy", 1)
    assert res.reissue("C1", "H99999")["error"] == "MISSING_HOLD"
    assert res.reissue("C2", h["hold_id"])["error"] == "MISSING_HOLD"
    clock.advance(11 * 60)
    assert res.reissue("C1", h["hold_id"])["error"] == "EXPIRED_HOLD"


def test_held_seats_are_not_offered_twice(res):
    f = a_flight(res)
    free = res.flights[f]["seats"]["economy"]
    res.hold_seats("C1", f, "economy", free)
    assert all(o["flight"] != f for o in res.options(res.flights[f]["to"], 1, "economy")["options"])


def test_busy_above_capacity_and_halving(res):
    res.per_minute, res.halve_at = 4, clock.STORM + timedelta(minutes=30)
    assert [res.options("MAD", 1, "economy")["ok"] for _ in range(5)] == [True] * 4 + [False]
    clock.advance(31 * 60)
    out = [res.options("MAD", 1, "economy") for _ in range(3)]
    assert [o["ok"] for o in out] == [True, True, False] and out[2]["error"] == "BUSY"


def test_only_the_owner_changes_a_case(tmp_path):
    store = CaseStore(tmp_path / "c.db")
    store.create(DisruptionCase(case_id="C", booking_ref="B", passengers=["A"], original_flight="F", cause="weather"))
    with pytest.raises(PermissionError):
        store.hand_off("C", "rebooking_agent", "rebooking", "rebooking_agent", "x")
    store.hand_off("C", "intake_agent", "rebooking", "rebooking_agent", "x")
    case, v = store.get("C")
    store.save(case, v)
    with pytest.raises(Conflict):
        store.save(case, v)
