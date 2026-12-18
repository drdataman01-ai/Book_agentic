"""Listings 9.2 and 9.3: the handoff contract and compensation in code."""
import pytest

from coral.case import DisruptionCase, hand_off
from coral.eu261 import eu261_cancellation


def case(**kw):
    return DisruptionCase(case_id="X", booking_ref="ABC123", passengers=["A"], original_flight="CR1",
                          cause="weather", **kw)


def test_the_books_two_refusals_and_one_handoff():
    with pytest.raises(ValueError, match="before a new itinerary"):
        hand_off(case(stage="rebooking", owner="rebooking_agent"), "care", "care_agent", "x")
    with pytest.raises(ValueError, match="rebooking -> closed"):
        hand_off(case(stage="rebooking", owner="rebooking_agent"), "closed", "nobody", "x")
    c = hand_off(case(), "rebooking", "rebooking_agent", "wants earliest flight, aisle")
    assert (c.stage, c.owner, c.history) == ("rebooking", "rebooking_agent",
                                             ["intake_agent -> rebooking_agent: wants earliest flight, aisle"])


def test_the_books_four_compensation_cases():
    assert [eu261_cancellation(*a) for a in [(900, True, "technical", 0, 5.0), (900, True, "weather", 0, 5.0),
                                             (2800, True, "crew", 2, 2.5), (5200, False, "technical", 0, 3.0)]] \
        == [250, 0, 200, 300]
