"""Listing 8.2: the faithfulness guardrail."""
from northgate.faithfulness import check_explanation, top_factors

ATTR = {"amount_vs_history": 0.41, "new_device": 0.22, "merchant_risk": 0.15,
        "geo_distance_km": 0.04, "hour_of_day": 0.02}


def test_the_books_two_summaries():
    good = ("Amount is 9x the cardholder's usual {factor:amount_vs_history}, "
            "on a device never seen before {factor:new_device}.")
    bad = "Unusual location {factor:geo_distance_km} at night {factor:hour_of_day}."
    assert check_explanation(good, ATTR) == []
    assert check_explanation(bad, ATTR) == ["cites 'geo_distance_km', which is not a top factor",
                                            "cites 'hour_of_day', which is not a top factor"]


def test_a_summary_must_cite_something():
    assert check_explanation("The amount is large.", ATTR) == ["cites no model factor"]


def test_small_attributions_are_not_top_factors():
    assert top_factors(ATTR) == {"amount_vs_history", "new_device", "merchant_risk"}
