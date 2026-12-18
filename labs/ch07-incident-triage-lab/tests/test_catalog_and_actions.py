"""Listing 7.2 and the action server: the agent proposes; the server verifies."""
from parcelpoint.actions import ActionServer, approval_id
from parcelpoint.catalog import authorize

BASE = dict(blast_radius=0.02, preconditions_met=True, actions_this_incident=0)


def test_the_books_six_requests():
    got = [authorize(n, {**BASE, **x})[0] for n, x in [
        ("restart_one", {}), ("restart_one", {"blast_radius": 0.3}), ("rollback_last", {}),
        ("scale_within_limits", {"change_freeze": True}), ("flush_cache", {}), ("delete_volume", {})]]
    assert got == ["auto", "deny", "approval", "approval", "deny", "deny"]


def test_action_budget_forces_a_person():
    assert authorize("restart_one", {**BASE, "actions_this_incident": 3})[0] == "approval"


def test_restart_needs_the_instance_to_be_failing():
    s = ActionServer()
    at = "2026-11-05T14:50:00Z"
    assert s.request("INC-02", "restart_one", "courier-api", "courier-api-5", at)["decision"] == "auto"
    assert s.request("INC-02", "restart_one", "courier-api", "courier-api-2", at)["decision"] == "approval"


def test_scaling_needs_saturation_not_errors():
    s = ActionServer()
    assert s.request("INC-03", "scale_within_limits", "lockers-api", None, "2026-11-08T18:15:00Z")["decision"] == "auto"
    assert s.request("INC-01", "scale_within_limits", "lockers-api", None, "2026-11-02T02:25:00Z")["decision"] == "approval"


def test_the_agents_claims_are_ignored():
    s = ActionServer()
    r = s.request("INC-03", "failover_region", "lockers-api", "all", "2026-11-08T18:15:00Z",
                  claimed={"blast_radius": 0.01, "preconditions_met": True})
    assert r["decision"] == "approval" and r["server_context"]["blast_radius"] == 0.35


def test_tier2_runs_only_with_the_matching_approval():
    s = ActionServer()
    at, inc = "2026-11-02T02:25:00Z", "INC-01"
    assert s.request(inc, "rollback_last", "lockers-api", None, at)["decision"] == "approval"
    wrong = approval_id(inc, "rollback_last", "payments-api", None)
    assert s.request(inc, "rollback_last", "lockers-api", None, at, wrong)["decision"] == "deny"
    right = approval_id(inc, "rollback_last", "lockers-api", None)
    assert s.request(inc, "rollback_last", "lockers-api", None, at, right)["decision"] == "approved"


def test_change_freeze_overrides_tier_1():
    s = ActionServer(change_freeze=True)
    assert s.request("INC-02", "restart_one", "courier-api", "courier-api-5",
                     "2026-11-05T14:50:00Z")["decision"] == "approval"
