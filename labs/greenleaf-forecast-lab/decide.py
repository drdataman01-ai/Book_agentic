"""Lab step 3: apply the decision rule to the backtest.

    python backtest.py && python decide.py

Reads runs/backtest.json and writes runs/decision.json, which names the winner
that publish_forecasts.py serves.
"""
import json
import sys
from pathlib import Path

from greenleaf.decision import CHALLENGER, INCUMBENT, MAX_CATEGORY_LOSS, MIN_GAIN, decide

LAB = Path(__file__).resolve().parent


def main():
    summary = json.loads((LAB / "runs/backtest.json").read_text())
    d = decide(summary)
    d["versions"] = {n: f["version"] for n, f in summary["forecasters"].items()}
    d["winner_version"] = d["versions"][d["winner"]]
    print(f"Rule: adopt {CHALLENGER} if simulated profit is at least {MIN_GAIN:.0%} above {INCUMBENT}, "
          f"with no category worse by more than {MAX_CATEGORY_LOSS:.0%}.")
    print(f"Overall gain: {d['gain']:+.1%}")
    for c, g in d["category_gains"].items():
        print(f"  {c:<9} {g:+.1%}")
    print(f"Decision: {'ADOPT' if d['adopt'] else 'DO NOT ADOPT'} -> serve {d['winner']} ({d['winner_version']})")
    for r in d["reasons"]:
        print(f"  reason: {r}")
    (LAB / "runs/decision.json").write_text(json.dumps(d, indent=1) + "\n")
    return d


if __name__ == "__main__":
    main()
    sys.exit(0)
