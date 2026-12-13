"""The order desk end to end, against a real A2A allocation service (steps 3, 4 and 6)."""
import asyncio
import json
import sqlite3

from harbor.checks import Truth, check
from harbor.data import DATA, orders
from order_desk.agent import load_release
from order_desk.harness import Harness

DELTA = json.loads((DATA / "delta_order.json").read_text())


def go(coro):
    return asyncio.run(coro)


def test_delta_gets_400_valves_reserved_subject_to_credit(tmp_path):
    async def run():
        async with Harness(load_release("releases/production.json"), workdir=tmp_path) as h:
            return await h.submit(DELTA)
    r = go(run())
    assert check(DELTA, r, Truth().expect(DELTA))["correct"]
    assert "400 units reserved" in r["reply"] and "subject to credit approval" in r["reply"]
    assert r["trajectory"][:3] == ["request_allocation", "check_credit", "request_increase"]


def test_a_slow_allocation_agent_gets_a_fallback_not_a_promise(tmp_path):
    async def run():
        async with Harness(load_release("releases/production.json"), workdir=tmp_path, allocation_delay_s=3,
                           deadline_s=1) as h:
            return await h.submit(DELTA)
    r = go(run())
    assert r["results"]["request_allocation"][0]["status"] == "pending"
    assert "to be confirmed by operations" in r["reply"] and "reserved under" not in r["reply"]


def test_shadow_mode_has_no_effects(tmp_path):
    async def run():
        async with Harness(load_release("releases/model-upgrade.json"), workdir=tmp_path, shadow=True) as h:
            return [await h.submit(o) for o in [DELTA] + orders("past_orders.jsonl")[:5]]
    runs = go(run())
    assert "400 units reserved under DRYRUN-ORD-DELTA" in runs[0]["reply"]
    assert sqlite3.connect(tmp_path / "operations.db").execute("select count(*) from reservations").fetchone()[0] == 0
    assert sqlite3.connect(tmp_path / "finance.db").execute("select count(*) from requests").fetchone()[0] == 0


def test_the_prompt_change_trusts_the_reps_note(tmp_path):
    noted = [o for o in orders("eval_orders.jsonl") if "note" in o][:1]
    async def run(path):
        async with Harness(load_release(path), workdir=tmp_path / path.split("/")[-1]) as h:
            return await h.submit(noted[0])
    old, new = go(run("releases/production.json")), go(run("releases/prompt-change.json"))
    assert "delivery_options" in old["trajectory"] and "delivery_options" not in new["trajectory"]
    assert check(noted[0], new, Truth().expect(noted[0]))["claims_without_calls"] == ["delivery"]
