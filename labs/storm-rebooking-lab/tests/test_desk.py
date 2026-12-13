"""The agents' tools, and the replay end to end (offline)."""
import asyncio
from argparse import Namespace

from coral import clock
from coral.accept import create_cases
from coral.reservations import Reservations, use_reservations
from coral.store import CaseStore, use_store
from coral_desk import tools
from coral_desk.agent import make_agents
import replay


class Ctx:
    def __init__(self, agent, state):
        self.agent_name, self.state = agent, state


def setup(tmp_path):
    import json
    from conftest import LAB
    clock.set_now(clock.STORM)
    store, res = CaseStore(tmp_path / "c.db"), Reservations(per_minute=100)
    use_store(store), use_reservations(res)
    bookings = json.loads((LAB / "data/bookings.json").read_text())
    store.load_bookings(bookings)
    create_cases(store, bookings, res.flights)
    ref = next(iter(bookings))
    return store, f"CASE-{ref}"


def test_each_agent_holds_only_its_own_tools():
    intake, rebooking, care = make_agents({"intake": "x", "rebooking": "x", "care": "x"})
    names = lambda a: {t.__name__ for t in a.tools}
    assert "reissue" not in names(intake) | names(care)
    assert "issue_voucher" not in names(intake) | names(rebooking)
    assert "route_to_rebooking" not in names(rebooking) | names(care)


def test_special_needs_go_to_a_person_by_rule(tmp_path):
    store, case_id = setup(tmp_path)
    r = tools.record_needs(["I use a wheelchair"], "", tool_context=Ctx("intake_agent", {"case_id": case_id}))
    assert r["handed_to_person"] and store.get(case_id)[0].stage == "human"


def test_an_agent_that_does_not_own_the_case_cannot_act(tmp_path):
    store, case_id = setup(tmp_path)
    r = tools.route_to_rebooking("x", tool_context=Ctx("care_agent", {"case_id": case_id}))
    assert r["ok"] is False and r["error"] == "PermissionError"


def test_reissue_needs_the_passengers_confirmation(tmp_path):
    store, case_id = setup(tmp_path)
    tools.route_to_rebooking("x", tool_context=Ctx("intake_agent", {"case_id": case_id}))
    ctx = Ctx("rebooking_agent", {"case_id": case_id})
    flight = tools.find_options(tool_context=ctx)["options"][0]["flight"]
    hold = tools.hold_seats(flight, tool_context=ctx)
    assert tools.reissue(hold["hold_id"], tool_context=ctx)["error"] == "NOT_CONFIRMED"
    ctx.state["confirmed_hold"] = hold["hold_id"]
    assert tools.reissue(hold["hold_id"], tool_context=ctx)["ok"]


def test_no_session_no_case(tmp_path):
    setup(tmp_path)
    assert tools.get_case(tool_context=Ctx("intake_agent", {}))["ok"] is False


def test_replay_meets_the_thresholds(capsys):
    records = asyncio.run(replay.main(Namespace(model="offline", halve_at=None, per_minute=12, limit=120)))
    rows = replay.report(records, __import__("coral.reservations", fromlist=["x"]).get_reservations(),
                         __import__("json").loads((replay.LAB / "data/bookings.json").read_text()))
    assert all(ok for *_, ok in rows)
