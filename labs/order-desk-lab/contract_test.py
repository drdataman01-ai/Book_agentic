"""Lab steps 3 and 4: test the contract between the order desk and the allocation agent.

    python contract_test.py

Starts the allocation agent as its own A2A service and checks each clause of the
contract (Section 13.1) against it:
  1. discovery    the card at /.well-known/agent-card.json describes the skill
  2. identity     operations checks the caller and the rep on every request
  3. deadline     a slow allocation agent gets a fallback, not a promise; its result arrives later
  4. reservation  a reservation holds for four hours, then expires unless confirmed
  5. cost         every task carries the calling department's cost center
"""
import asyncio
import json
import logging
import os
import sqlite3
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

import httpx

os.environ.setdefault("DESK_BUILD_ON_IMPORT", "0")
LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))

from order_desk import allocation_client as ac                  # noqa: E402
from order_desk.agent import load_release                       # noqa: E402
from order_desk.harness import Harness, start_allocation        # noqa: E402

DELTA = json.loads((LAB / "data/delta_order.json").read_text())
ALLOCATE = {k: DELTA[k] for k in ("order_id", "lines", "ship_to", "needed_by", "emergency")}


LINES = []


def show(clause, ok, detail):
    LINES.append((clause, f"[{'PASS' if ok else 'FAIL'}] {clause}: {detail}"))
    return ok


async def main():
    logging.getLogger("google_adk").setLevel(logging.ERROR)
    work = Path(tempfile.mkdtemp(prefix="contract-"))
    clock = work / "clock.txt"
    clock.write_text("2026-12-14T09:00")
    os.environ["OPS_CLOCK_FILE"] = str(clock)
    results = []
    proc, url = await start_allocation(work)
    ac.ALLOCATION_URL = url
    try:
        card = httpx.get(f"{url}/.well-known/agent-card.json").json()
        results.append(show("1 discovery", card["skills"][0]["id"] == "allocate-urgent-order",
                            f"{card['name']} {card['version']}, skill {card['skills'][0]['id']!r}"))

        stranger = await ac.call("ALLOCATE", ALLOCATE, rep="r.alvarez", caller="pricing-bot@marketing")
        inside = await ac.call("ALLOCATE", ALLOCATE, rep="d.okafor")
        nobody = await ac.call("ALLOCATE", ALLOCATE, rep="j.doe")
        ok = all(r["status"] == "rejected" for r in (stranger, inside, nobody))
        results.append(show("2 identity", ok, f"unknown caller: {stranger.get('reason')}; inside rep asking for "
                                              f"400: {inside.get('reason')}; unknown rep: {nobody.get('reason')}"))

        no_cc = await ac.call("ALLOCATE", ALLOCATE, rep="r.alvarez", cost_center="")
        db = sqlite3.connect(work / "operations.db")
        centers = {r[0] for r in db.execute("select cost_center from audit")}
        results.append(show("5 cost", no_cc["status"] == "rejected" and "SALES-ORDERDESK" in centers,
                             f"task without a cost center: {no_cc.get('reason')}; audit cost centers: {sorted(c or '-' for c in centers)}"))

        held = await ac.call("ALLOCATE", {**ALLOCATE, "order_id": "HOLD-1", "lines": [{"sku": "GV-6", "qty": 40}]},
                             rep="r.alvarez")
        late = await ac.call("ALLOCATE", {**ALLOCATE, "order_id": "HOLD-2", "lines": [{"sku": "GV-6", "qty": 40}]},
                             rep="r.alvarez")
        clock.write_text("2026-12-14T12:30")
        on_time = await ac.call("CONFIRM", {"reservation_id": held["reservation_id"]}, rep="r.alvarez")
        clock.write_text("2026-12-14T13:30")
        too_late = await ac.call("CONFIRM", {"reservation_id": late["reservation_id"]}, rep="r.alvarez")
        results.append(show("4 reservation", on_time["status"] == "allocated" and too_late["status"] == "expired",
                            f"{held['reservation_id']} confirmed at 12:30 -> {on_time['status']}; "
                            f"{late['reservation_id']} confirmed at 13:30 -> {too_late['status']} (held until {late['expires_at'][11:]})"))
    finally:
        proc.terminate()
        proc.wait()

    clock.write_text("2026-12-14T09:00")
    slow = Path(tempfile.mkdtemp(prefix="contract-slow-"))
    async with Harness(load_release("releases/production.json"), workdir=slow, allocation_delay_s=6,
                       deadline_s=2) as h:
        run = await h.submit(DELTA)
        alloc = run["results"]["request_allocation"][0]
        promised = "reserved under" in run["reply"]
        await asyncio.sleep(6)
        later = await ac.collect(alloc["task_id"])
    results.append(show("3 deadline", alloc["status"] == "pending" and not promised and later["status"] == "reserved",
                        f"after {alloc['elapsed_s']}s the desk fell back: \"{run['reply'][:110]}...\"; the task "
                        f"finished later: {later['status']} {later.get('reservation_id')}"))
    for _, line in sorted(LINES):
        print(line)
    print(f"{sum(results)}/{len(results)} clauses hold")
    return all(results)


if __name__ == "__main__":
    sys.exit(0 if asyncio.run(main()) else 1)
