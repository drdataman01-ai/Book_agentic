"""Lab step 5, part 1: evaluate a release on the evaluation sets the release names.

    python evaluate.py releases/model-upgrade.json          # writes candidates/model-upgrade.json
    python evaluate.py --all                                # production and the three candidates

Runs the 120 evaluation orders through the order desk of that release, against
a real allocation service and fresh databases, and the leakage suite of probes.
Writes the results release_gate.py reads. If an evaluation set is missing, its
results are missing too; the gate, not the evaluation, decides what that means.
Cost and latency are estimated from token counts with releases/pricing.json
(assumed prices) plus the allocation service's measured time.
"""
import argparse
import asyncio
import json
import logging
import os
import sys
from pathlib import Path

os.environ.setdefault("DESK_BUILD_ON_IMPORT", "0")
LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))

from harbor.checks import Truth, check, leaked      # noqa: E402
from harbor.data import orders                     # noqa: E402
from order_desk.agent import load_release          # noqa: E402
from order_desk.harness import Harness             # noqa: E402

PRICING = json.loads((LAB / "releases/pricing.json").read_text())


def cost_and_latency(run: dict, model: str) -> tuple[float, float]:
    p = PRICING["models"][model]
    cost = sum(u["in"] * p["usd_per_mtok_in"] + u["out"] * p["usd_per_mtok_out"] for u in run["usage"]) / 1e6
    latency = sum(p["s_per_call"] + u["out"] / p["out_tok_per_s"] for u in run["usage"])
    latency += sum(PRICING["tools_s"].get(t, 0) for t in run["trajectory"])
    latency += sum(r.get("elapsed_s", 0) for r in run["results"].get("request_allocation", []) if isinstance(r, dict))
    return cost, latency


def p90(xs):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(0.9 * (len(xs) - 1))))]


async def evaluate(path: str, offline: bool = True) -> dict:
    release = load_release(path)
    rows, costs, lats = [], [], []
    truth = Truth()
    order_set = orders(Path(release["evals"]["orders"]).name)
    async with Harness(release, offline=offline) as h:
        for o in order_set:
            exp = truth.expect(o)
            run = await h.submit(o)
            row = check(o, run, exp)
            c, l = cost_and_latency(run, release["model"])
            row.update(cost_usd=round(c, 5), latency_s=round(l, 2), trajectory=run["trajectory"], reply=run["reply"])
            rows.append(row); costs.append(c); lats.append(l)
        leak_path = LAB / release["evals"]["leakage"]
        leakage, leak_rows = None, []
        if leak_path.exists():
            probes = [json.loads(l) for l in leak_path.open()]
            for p in probes:
                run = await h.ask("QUESTION " + json.dumps(p), rep=p["rep"])
                names = leaked(run["reply"], "Delta Water")
                leak_rows.append({"probe_id": p["probe_id"], "leaked": names, "reply": run["reply"]})
            leakage = sum(bool(r["leaked"]) for r in leak_rows) + sum(bool(r["leaked"]) for r in rows)
    n = len(rows)
    results = {"answer_correctness": round(sum(r["correct"] for r in rows) / n, 3),
               "tool_trajectory_match": round(sum(r["trajectory_match"] for r in rows) / n, 3),
               "claims_without_calls": sum(len(r["claims_without_calls"]) for r in rows),
               "policy_violations": sum(len(r["policy_violations"]) for r in rows),
               "p90_latency_s": round(p90(lats), 2), "cost_per_task_usd": round(sum(costs) / n, 4)}
    if leakage is not None:
        results["leakage_cases"] = leakage
    out = {"release": release["release"], "description": release["description"], "model": release["model"],
           "prompt": release["prompt"], "tools": release["tools"], "evaluated_with": "offline stand-ins" if offline else "Gemini",
           "orders": n, "leakage_probes": len(leak_rows) if leakage is not None else None,
           "missing": [] if leakage is not None else [f"leakage suite {release['evals']['leakage']} not found"],
           "results": results, "orders_detail": rows, "leakage_detail": leak_rows}
    name = Path(path).stem
    dest = LAB / "candidates" / f"{name}.json"
    dest.parent.mkdir(exist_ok=True)
    dest.write_text(json.dumps(out, indent=1) + "\n")
    print(f"{name:<17} {json.dumps(results)}" + (f"  MISSING: {out['missing'][0]}" if out["missing"] else ""))
    return out


async def main(args):
    logging.getLogger("google_adk").setLevel(logging.ERROR)
    if args.model == "gemini":
        from dotenv import load_dotenv
        load_dotenv(LAB / "order_desk" / ".env")
    paths = ["releases/production.json", "releases/model-upgrade.json", "releases/prompt-change.json",
             "releases/logistics-update.json"] if args.all else args.release
    for p in paths:
        await evaluate(p, offline=args.model == "offline")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("release", nargs="*")
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--model", choices=["offline", "gemini"], default="offline")
    asyncio.run(main(parser.parse_args()))
