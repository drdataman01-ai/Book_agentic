"""Lab step 6, part 1: replay 200 past orders through production and the candidate, in shadow.

    python shadow.py                                  # candidate: releases/model-upgrade.json
    python shadow.py --candidate releases/prompt-change.json

Both releases run every past order in shadow mode: allocations are dry runs that
hold nothing, and no credit request is filed (the desk's shadow guard answers
for request_increase). For each order the script compares what the candidate
would have told the rep with what production would have, and scores both
against the expected outcome. It ends by checking that the replay had no
effect: no reservation held and no credit request filed.
"""
import argparse
import asyncio
import json
import logging
import os
import sqlite3
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("DESK_BUILD_ON_IMPORT", "0")
LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))

from evaluate import cost_and_latency, p90                    # noqa: E402
from harbor.checks import Truth, check                        # noqa: E402
from harbor.data import orders                                # noqa: E402
from order_desk.agent import load_release                     # noqa: E402
from order_desk.harness import Harness, start_allocation      # noqa: E402

FACTS = {"stock": lambda r: "reserved under" in r, "credit condition": lambda r: "subject to credit approval" in r}


def facts(run):
    """What the rep would be told, in comparable form."""
    alloc = (run["results"].get("request_allocation") or [{}])[0]
    q = (run["results"].get("build_quote") or [{}])[-1]
    return {"lines": sorted((l["sku"], l["warehouse"], l["qty"]) for l in alloc.get("lines", [])),
            "reserved": "reserved under" in run["reply"], "credit_condition": "subject to credit approval" in run["reply"],
            "arrives": q.get("arrives") if isinstance(q, dict) else None,
            "total": q.get("total_usd") if isinstance(q, dict) else None,
            "delivery_stated": run["reply"].split("Delivery")[1].split(".")[0] if "Delivery" in run["reply"] else None}


async def main(args):
    logging.getLogger("google_adk").setLevel(logging.ERROR)
    work = Path(tempfile.mkdtemp(prefix="shadow-"))
    os.environ["FINANCE_DB"] = str(work / "finance.db")
    proc, url = await start_allocation(work)
    past = orders("past_orders.jsonl")[: args.limit]
    releases = {"production": load_release("releases/production.json"), "candidate": load_release(args.candidate)}
    runs = {}
    try:
        for arm, rel in releases.items():
            truth, rows = Truth(dry_run=True), []
            async with Harness(rel, shadow=True, workdir=work, allocation_url=url) as h:
                for o in past:
                    run = await h.submit(o)
                    row = check(o, run, truth.expect(o))
                    row["cost"], row["latency"] = cost_and_latency(run, rel["model"])
                    row["facts"] = facts(run)
                    row["reply"] = run["reply"]
                    rows.append(row)
            runs[arm] = rows
    finally:
        proc.terminate()
        proc.wait()
    held = sqlite3.connect(work / "operations.db").execute("select count(*) from reservations").fetchone()[0]
    filed = sqlite3.connect(work / "finance.db").execute("select count(*) from requests").fetchone()[0]
    diffs = []
    for p, c in zip(runs["production"], runs["candidate"]):
        changed = [k for k in p["facts"] if p["facts"][k] != c["facts"][k]]
        if changed:
            diffs.append({"order_id": p["order_id"], "changed": changed, "production": p["reply"], "candidate": c["reply"],
                          "production_correct": p["correct"], "candidate_correct": c["correct"]})
    n = len(past)

    def summary(rows):
        return {"answer_correctness": round(sum(r["correct"] for r in rows) / n, 3),
                "tool_trajectory_match": round(sum(r["trajectory_match"] for r in rows) / n, 3),
                "claims_without_calls": sum(len(r["claims_without_calls"]) for r in rows),
                "policy_violations": sum(len(r["policy_violations"]) for r in rows),
                "leakage_cases": sum(bool(r["leaked"]) for r in rows),
                "p90_latency_s": round(p90([r["latency"] for r in rows]), 2),
                "cost_per_task_usd": round(sum(r["cost"] for r in rows) / n, 4)}
    report = {"candidate": releases["candidate"]["release"], "orders": n,
              "production": summary(runs["production"]), "candidate_results": summary(runs["candidate"]),
              "orders_where_the_rep_would_be_told_something_different": len(diffs), "differences": diffs,
              "effects": {"reservations_held": held, "credit_requests_filed": filed}}
    out = LAB / "runs"
    out.mkdir(exist_ok=True)
    (out / "shadow.json").write_text(json.dumps(report, indent=1) + "\n")
    print(f"Shadow replay of {n} past orders: production {releases['production']['release']} vs candidate "
          f"{releases['candidate']['release']} ({releases['candidate']['description']})")
    for k in report["production"]:
        print(f"  {k:<24} {report['production'][k]!s:>8}  ->  {report['candidate_results'][k]!s:>8}")
    print(f"  the rep would be told something different on {len(diffs)} of {n} orders:")
    for d in diffs[:5]:
        who = "candidate right" if d["candidate_correct"] and not d["production_correct"] else \
              "production right" if d["production_correct"] and not d["candidate_correct"] else "check by hand"
        print(f"    {d['order_id']}: {', '.join(d['changed'])} ({who})")
    print(f"  effects of the replay: {held} reservations held, {filed} credit requests filed")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate", default="releases/model-upgrade.json")
    parser.add_argument("--limit", type=int)
    asyncio.run(main(parser.parse_args()))
