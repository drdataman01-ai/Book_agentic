"""Lab step 5: the coders review the run, and the final codes go to billing.

    python review.py                    # reviews the last production run
    python review.py --run R-B-2026-46-v1-abc123

The coder is simulated (larkspur/coder.py) from the answer key. Writes
coder_actions (one row per decision) and billing_releases (one row per stay).
"""
import argparse
import json
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))

from larkspur.coder import MINUTES_FROM_SCRATCH, review_run   # noqa: E402
from larkspur.warehouse import connect                         # noqa: E402


def last_run(purpose: str = "production") -> str:
    f = LAB / "runs" / f"last_{purpose}_run.txt"
    if not f.exists():
        raise SystemExit(f"No {purpose} run recorded in runs/. Run run_coding.py first, or pass --run.")
    return f.read_text().strip()


def review(wh, run_id: str) -> dict:
    """Simulate the coders on one production run; write coder_actions and billing_releases."""
    if wh.scalar("SELECT COUNT(*) AS n FROM coder_actions WHERE run_id = @r", r=run_id):
        raise SystemExit(f"{run_id} has already been reviewed; actions are never rewritten.")
    run = wh.query("SELECT * FROM out_runs WHERE run_id = @r", r=run_id)
    if not run:
        raise SystemExit(f"No manifest for {run_id}: the run did not finish, so it cannot be reviewed.")
    batch_id = run[0]["batch_id"]
    stays = {r["encounter_id"]: r for r in wh.query("SELECT * FROM in_encounters WHERE batch_id = @b", b=batch_id)}
    lines = {}
    for l in wh.query("SELECT encounter_id, line_no, code, role, status, failures FROM out_suggestions "
                      "WHERE run_id = @r ORDER BY encounter_id, line_no", r=run_id):
        lines.setdefault(l["encounter_id"], []).append(l)
    exceptions = {e["encounter_id"]: e["reason"] for e in wh.query(
        "SELECT encounter_id, reason FROM out_exceptions WHERE run_id = @r AND reason <> 'NOT_READY'", r=run_id)}
    key = json.loads((LAB / "data" / "answer_key.json").read_text())
    actions, releases, minutes = review_run(run_id, {"batch_id": batch_id}, stays, lines, exceptions, key)
    wh.load("coder_actions", actions)
    wh.load("billing_releases", releases)
    counts = {}
    for a in actions:
        counts[a["action"]] = counts.get(a["action"], 0) + 1
    return {"released": len(releases), "actions": counts, "minutes": sum(minutes.values()) / len(minutes)}


def main(args):
    run_id = args.run or last_run()
    r = review(connect(), run_id)
    print(f"{run_id}: {r['released']} stays reviewed and released; actions {r['actions']}; "
          f"{r['minutes']:.1f} coder minutes per stay against {MINUTES_FROM_SCRATCH:.0f} from scratch")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--run")
    main(p.parse_args())
