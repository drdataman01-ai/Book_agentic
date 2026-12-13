"""Operations' policy: identity, free stock only, four-hour holds, no names (step 3)."""
from datetime import datetime

import pytest

from harbor.data import customer_names
from harbor.operations import Operations

META = {"caller": "order-desk@sales", "on_behalf_of": "r.alvarez", "cost_center": "SALES-ORDERDESK"}
DELTA = [{"sku": "GV-6", "qty": 400}]


@pytest.fixture()
def ops(tmp_path):
    t = {"now": datetime(2026, 12, 14, 9, 0)}
    o = Operations(tmp_path / "ops.db", clock=lambda: t["now"])
    o.t = t
    return o


def test_authorize_checks_caller_rep_role_and_cost_center(ops):
    assert ops.authorize(META, DELTA) is None
    assert "not a registered client" in ops.authorize({**META, "caller": "pricing-bot@marketing"}, DELTA)
    assert "not a Harbor sales rep" in ops.authorize({**META, "on_behalf_of": "j.doe"}, DELTA)
    assert "at most 200" in ops.authorize({**META, "on_behalf_of": "d.okafor"}, DELTA)
    assert "cost center" in ops.authorize({**META, "cost_center": ""}, DELTA)


def test_delta_is_served_from_free_stock_only(ops):
    r = ops.reserve("ORD-DELTA", DELTA, "Jackson, MS", META)
    assert r["status"] == "reserved" and sum(l["qty"] for l in r["lines"]) == 400
    for w in ("HOU", "MEM", "CLE"):
        f = ops.free(w, "GV-6")
        assert f["free"] + f["reserved"] + f["committed_to_other_customers"] == f["on_hand"]
    assert ops.reserve("MORE", [{"sku": "GV-6", "qty": 40}], "Jackson, MS", META)["status"] == "planner_needed"


def test_a_hold_lapses_after_four_hours_unless_confirmed(ops):
    a = ops.reserve("A", [{"sku": "GV-6", "qty": 10}], "Dallas, TX", META)
    b = ops.reserve("B", [{"sku": "GV-6", "qty": 10}], "Dallas, TX", META)
    ops.t["now"] = datetime(2026, 12, 14, 12, 59)
    assert ops.confirm(a["reservation_id"], META)["status"] == "allocated"
    ops.t["now"] = datetime(2026, 12, 14, 13, 1)
    assert ops.confirm(b["reservation_id"], META)["status"] == "expired"
    assert ops.confirm(a["reservation_id"], META)["status"] == "allocated"


def test_a_dry_run_answers_the_same_and_holds_nothing(ops):
    dry = ops.reserve("D", DELTA, "Jackson, MS", {**META, "dry_run": True})
    assert dry["status"] == "reserved" and dry["reservation_id"].startswith("DRYRUN")
    assert ops.db.execute("select count(*) from reservations").fetchone()[0] == 0
    assert ops.reserve("ORD-DELTA", DELTA, "Jackson, MS", META)["lines"] == dry["lines"]


def test_results_never_name_another_customer(ops):
    text = str(ops.availability("GV-6")) + str(ops.reserve("X", DELTA, "Jackson, MS", META))
    assert not any(n in text for n in customer_names())
