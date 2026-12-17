"""The decision rule, written before the backtest (Section 12.6)."""
from greenleaf.decision import decide


def summary(new, old, cats_new, cats_old):
    def entry(total, cats):
        return {"all": {"profit": total}, "by_category": {c: {"profit": p} for c, p in cats.items()}}
    return {"forecasters": {"foundation_model": entry(new, cats_new), "seasonal_ets": entry(old, cats_old)}}


OLD = {"produce": 100.0, "bakery": 100.0}


def test_adopt_when_the_gain_is_enough_and_no_category_is_hurt():
    d = decide(summary(103, 100, {"produce": 104, "bakery": 102}, OLD))
    assert d["adopt"] and d["winner"] == "foundation_model" and not d["reasons"]


def test_do_not_adopt_below_two_percent():
    d = decide(summary(101.9, 100, {"produce": 102, "bakery": 101.8}, OLD))
    assert not d["adopt"] and d["winner"] == "seasonal_ets" and d["reasons"]


def test_do_not_adopt_when_one_category_is_more_than_one_percent_worse():
    d = decide(summary(105, 100, {"produce": 111.5, "bakery": 98.5}, OLD))
    assert not d["adopt"] and any("bakery" in r for r in d["reasons"])


def test_a_category_exactly_one_percent_worse_is_allowed():
    assert decide(summary(105, 100, {"produce": 111, "bakery": 99}, OLD))["adopt"]
