"""The forecast server's tools and the nightly batch's guard."""
import numpy as np
import pytest

from greenleaf import service, store
from greenleaf.data import load
from greenleaf.standin import StandIn
import publish_forecasts


@pytest.fixture()
def con(tmp_path):
    c = store.connect(tmp_path / "f.db")
    d = load()
    publish_forecasts.publish(d["history_days"], d, StandIn(), c, d["sales"])
    return c


def proposed():
    return next(p for p in load()["promotions"] if p["status"] == "proposed")


def test_get_forecast_reads_the_store_and_never_runs_a_model(con, monkeypatch):
    monkeypatch.setattr(service, "model", lambda: (_ for _ in ()).throw(AssertionError("ran a model")))
    r = service.get_forecast(con, "S01", "P001", 3)
    assert len(r["days"]) == 3 and len(r["days"][0]["quantiles"]) == 9 and r["model_version"]
    assert "error" in service.get_forecast(con, "S01", "P001", 30)


def test_what_if_raises_demand_during_a_proposed_promotion_only(con):
    p = proposed()
    r = service.what_if(con, "S03", p["product_id"], p["promotion_id"])
    inside = [x for x in r["days"] if p["start"] <= x["day"] <= p["end"]]
    before = [x for x in r["days"] if x["day"] < p["start"]]
    assert all(x["with_promotion"][4] > x["baseline"][4] for x in inside)
    assert all(x["with_promotion"] == x["baseline"] for x in before)
    assert r["expected_units"]["with_promotion"] > r["expected_units"]["baseline"]


def test_what_if_refuses_bad_requests(con):
    p = proposed()
    other = next(x["product_id"] for x in load()["products"] if x["product_id"] != p["product_id"])
    assert "error" in service.what_if(con, "S03", other, p["promotion_id"])
    assert "error" in service.what_if(con, "S03", p["product_id"], "PR-00001")      # ended
    assert "error" in service.what_if(con, "S03", p["product_id"], "NOPE")


def test_what_if_stops_at_the_nightly_budget(con, monkeypatch):
    monkeypatch.setattr(service, "WHAT_IF_BUDGET", 3)
    p = proposed()
    results = [service.what_if(con, "S03", p["product_id"], p["promotion_id"]) for _ in range(4)]
    assert all("error" not in r for r in results[:3]) and "budget" in results[3]["error"]


def test_the_batch_refuses_to_publish_when_a_feed_drops_a_store(tmp_path):
    d = load()
    T = d["history_days"]
    c = store.connect(tmp_path / "g.db")
    m = StandIn()
    assert publish_forecasts.publish(T - 1, d, m, c, d["sales"])
    broken = d["sales"].copy()
    broken[:len(d["products"]), T - 7:T] = 0
    assert not publish_forecasts.publish(T, d, m, c, broken)
    assert store.latest_night(c) == d["dates"][T - 2]          # still serving the previous night
    assert publish_forecasts.publish(T, d, m, c, d["sales"])
