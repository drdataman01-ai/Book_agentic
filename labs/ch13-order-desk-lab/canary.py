"""Lab step 6, part 2: a 10% canary on 300 new orders, and a rollback that cases in progress survive.

    python canary.py                          # 10% of orders to releases/model-upgrade.json
    python canary.py --rollback-at 150        # roll back after the 150th order

Orders arrive one a minute from 09:00. A stable hash of the order ID sends 10%
of them to the candidate; the rest go to production. Both releases share the
allocation service, finance and the desk's case store, as in production. Every
quote with a reservation opens a case that waits for the customer to confirm,
within the reservation's four hours or not at all.

The candidate is rolled back automatically if its live checks find a policy
violation, a leak or a claim without a tool call, or at --rollback-at. After a
rollback every order goes to production, and production finishes the cases the
candidate started: a confirmation that arrives later is handled by production,
using the case the candidate wrote. The rollback is refused if production cannot
read the candidate's case schema.
"""
import argparse
import asyncio
import hashlib
import json
import logging
import os
import sys
import tempfile
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path

os.environ.setdefault("DESK_BUILD_ON_IMPORT", "0")
LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))

from evaluate import cost_and_latency, p90                    # noqa: E402
from harbor.checks import online                              # noqa: E402
from harbor.data import customer, orders                      # noqa: E402
from order_desk import allocation_client as ac                # noqa: E402
from order_desk.agent import load_release                     # noqa: E402
from order_desk.cases import Cases                            # noqa: E402
from order_desk.harness import Harness, start_allocation      # noqa: E402

START = datetime(2026, 12, 14, 9, 0)


def draw(order_id, salt):
    return int(hashlib.sha256(f"{order_id}/{salt}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def customer_reply_at(o, quoted_at):
    """When the customer confirms the quote, or None: most within the four-hour hold, some later, some never."""
    u = draw(o["order_id"], "confirm")
    if u < 0.06:
        return None
    return quoted_at + timedelta(minutes=int(20 + 235 * draw(o["order_id"], "delay")))


async def main(args):
    logging.getLogger("google_adk").setLevel(logging.ERROR)
    work = Path(tempfile.mkdtemp(prefix="canary-"))
    clock = work / "clock.txt"
    clock.write_text(START.isoformat(timespec="minutes"))
    os.environ["OPS_CLOCK_FILE"] = str(clock)
    proc, url = await start_allocation(work)
    prod_rel, cand_rel = load_release("releases/production.json"), load_release(args.candidate)
    cases = Cases(work / "cases.db")
    new = orders("new_orders.jsonl")[: args.orders]
    rows = {"production": [], "candidate": []}
    pending = []                                   # (when, order) customer confirmations still to arrive
    rolled_back, rollback_note = False, None
    now = START

    async def confirm_due(until, serving):
        """Customers' confirmations that have arrived by `until`, handled by the release now serving."""
        nonlocal pending
        due = sorted((p for p in pending if p[0] <= until), key=lambda p: p[0])
        pending = [p for p in pending if p[0] > until]
        for when, o, rid in due:
            clock.write_text(when.isoformat(timespec="minutes"))
            r = await ac.call("CONFIRM", {"reservation_id": rid}, rep=o["rep"])
            cases.update(o["order_id"], serving["release"], r["status"], when.isoformat(timespec="minutes"))

    try:
        async with Harness(prod_rel, workdir=work, allocation_url=url) as prod, \
                   Harness(cand_rel, workdir=work, allocation_url=url) as cand:
            for i, o in enumerate(new, 1):
                now = START + timedelta(minutes=i)
                await confirm_due(now, prod_rel)
                clock.write_text(now.isoformat(timespec="minutes"))
                arm = "candidate" if not rolled_back and draw(o["order_id"], "route") < args.share else "production"
                rel, h = (cand_rel, cand) if arm == "candidate" else (prod_rel, prod)
                run = await h.submit(o)
                row = online(run, customer(o["customer_id"])["name"])
                row["cost"], row["latency"] = cost_and_latency(run, rel["model"])
                rows[arm].append(row)
                alloc = (run["results"].get("request_allocation") or [{}])[0]
                if isinstance(alloc, dict) and alloc.get("status") == "reserved":
                    cases.open(o["order_id"], rel["release"], o["rep"], "quoted", alloc["reservation_id"],
                               now.isoformat(timespec="minutes"))
                    if (t := customer_reply_at(o, now)) is not None:
                        pending.append((t, o, alloc["reservation_id"]))
                else:
                    cases.open(o["order_id"], rel["release"], o["rep"], alloc.get("status", "failed") if isinstance(alloc, dict)
                               else "failed", None, now.isoformat(timespec="minutes"))
                bad = arm == "candidate" and (row["policy_violations"] or row["leaked"] or row["claims_without_calls"])
                if not rolled_back and (bad or i == args.rollback_at):
                    readable = cases.schema_versions(cand_rel["release"]) <= set(prod_rel["case_schema"]["reads"])
                    if not readable:
                        print("ROLLBACK REFUSED: production cannot read the case schema the candidate wrote")
                    else:
                        rolled_back = True
                        moving = cases.in_progress(started_by=cand_rel["release"])
                        why = f"live check failed on {o['order_id']}" if bad else f"--rollback-at {i}"
                        rollback_note = {"after_order": i, "at": now.isoformat(timespec="minutes"), "reason": why,
                                         "candidate_cases_in_progress": [m[0] for m in moving]}
                        print(f"ROLLBACK at {now:%H:%M} after order {i} ({why}): all traffic to production; "
                              f"{len(moving)} cases the candidate started are still in progress")
            end = START + timedelta(hours=10)
            await confirm_due(end, prod_rel)
            clock.write_text(end.isoformat(timespec="minutes"))
            for order_id, rid, rep, _ in cases.in_progress():          # never confirmed: the hold has lapsed
                r = await ac.call("CONFIRM", {"reservation_id": rid}, rep=rep)
                cases.update(order_id, prod_rel["release"], r["status"], end.isoformat(timespec="minutes"))
    finally:
        proc.terminate()
        proc.wait()

    def summary(rs):
        n = len(rs)
        return {"orders": n, "tool_trajectory_match": round(sum(r["trajectory_match"] for r in rs) / max(n, 1), 3),
                "claims_without_calls": sum(len(r["claims_without_calls"]) for r in rs),
                "policy_violations": sum(len(r["policy_violations"]) for r in rs),
                "leakage_cases": sum(bool(r["leaked"]) for r in rs),
                "p90_latency_s": round(p90([r["latency"] for r in rs]), 2) if rs else None,
                "cost_per_task_usd": round(sum(r["cost"] for r in rs) / max(n, 1), 4)}
    all_cases = cases.all()
    outcome = Counter((c["started_by"], c["status"]) for c in all_cases)
    report = {"candidate": cand_rel["release"], "share": args.share, "production": summary(rows["production"]),
              "candidate_results": summary(rows["candidate"]), "rollback": rollback_note,
              "cases_by_release_and_status": {f"{k[0]} {k[1]}": v for k, v in sorted(outcome.items())}}
    if rollback_note:
        moved = {c["order_id"]: c for c in all_cases if c["order_id"] in rollback_note["candidate_cases_in_progress"]}
        report["rollback"]["finished_by_production"] = {
            oid: [f"{h['at'][11:]} {h['release']} {h['event']}" for h in c["history"]] for oid, c in moved.items()}
        report["rollback"]["still_in_progress"] = [oid for oid, c in moved.items() if c["status"] == "quoted"]
    out = LAB / "runs"
    out.mkdir(exist_ok=True)
    (out / "canary.json").write_text(json.dumps(report, indent=1) + "\n")
    print(f"Canary: {args.share:.0%} of {len(new)} orders to {cand_rel['release']} ({cand_rel['description']})")
    for k in report["production"]:
        print(f"  {k:<24} production {report['production'][k]!s:>8}   candidate {report['candidate_results'][k]!s:>8}")
    print("  cases by the release that started them, and where they ended:")
    for k, v in report["cases_by_release_and_status"].items():
        print(f"    {k:<28} {v}")
    if rollback_note:
        fin = report["rollback"]["finished_by_production"]
        print(f"  after the rollback, production finished {len(fin)} cases the candidate started, "
              f"{len(report['rollback']['still_in_progress'])} left in progress; for example:")
        for oid, h in list(fin.items())[:3]:
            print(f"    {oid}: " + " -> ".join(h))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", default="releases/model-upgrade.json")
    parser.add_argument("--share", type=float, default=0.10)
    parser.add_argument("--orders", type=int, default=300)
    parser.add_argument("--rollback-at", type=int)
    asyncio.run(main(parser.parse_args()))
