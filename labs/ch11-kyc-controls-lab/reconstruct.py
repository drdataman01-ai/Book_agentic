"""Lab step 5: reconstruct one application from the audit trail alone, then tamper with it.

    python reconstruct.py K-0007            # the full story of one case, from the trail
    python reconstruct.py K-0007 --tamper   # change one past entry and show verification fail

An examiner asks "why did you open this account?" The answer comes from the
trail and nothing else: who or what acted, in which version, on which
evidence (by ID and hash), and in what order. Then edit one entry, as a
person covering a mistake would, and run Listing 11.1's verify: the chain
breaks at the edited entry.
"""
import argparse
import copy
import json
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))

from kestrel.audit_log import _digest, verify   # noqa: E402

SHOW = ["entries", "hits", "status", "reference", "passed", "problems", "flags", "complete", "rating", "factors",
        "route", "reasons", "entry_id", "reason_code", "basis", "blocked_phrases"]


def load_trail():
    return [json.loads(l) for l in (LAB / "runs/trail.jsonl").open()]


def story(trail, case_id):
    lines = []
    for e in (x for x in trail if x["case_id"] == case_id):
        d = e["details"]
        shown = {k: d[k] for k in SHOW if k in d and d[k] not in ([], None)}
        if "documents" in d:
            shown["documents"] = {k: v[:12] + "..." for k, v in d["documents"].items()}
        for k in ("doc_sha256", "fields_sha256", "analysis_sha256", "memo_sha256"):
            if k in d:
                shown[k] = (d[k][0] if isinstance(d[k], list) else d[k])[:12] + "..."
        lines.append(f"  #{e['seq']:<5} {e['time'][11:19]}  {e['actor']:<34} {e['action']:<18} "
                     + ", ".join(f"{k}={v}" for k, v in shown.items()))
    return lines


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("case_id")
    parser.add_argument("--tamper", action="store_true")
    args = parser.parse_args(argv)
    trail = load_trail()
    lines = story(trail, args.case_id)
    if not lines:
        sys.exit(f"no entries for {args.case_id}")
    print(f"Case {args.case_id}, from the audit trail alone ({len(lines)} entries):")
    print("\n".join(lines))
    print(f"\nChain verification over all {len(trail):,} entries: first break at {verify(trail)}")
    if args.tamper:
        forged = copy.deepcopy(trail)
        target = next(e for e in forged if e["case_id"] == args.case_id and e["action"] == "rated")
        old = target["details"]["rating"]
        target["details"]["rating"] = "low" if old != "low" else "high"
        print(f"\nTamper: entry #{target['seq']} risk rating changed from {old} to {target['details']['rating']}")
        print(f"Chain verification: first break at {verify(forged)}")
        first = verify(forged)
        body = {k: v for k, v in target.items() if k != "hash"}
        target["hash"] = _digest(body)            # a careful forger recomputes the edited entry's hash
        print(f"With that entry's hash recomputed, the next entry's 'prev' no longer matches: "
              f"first break at {verify(forged)}")
        print("To hide the edit the forger must rewrite every later entry, and the copy in write-once "
              "storage still disagrees from that point on.")
        return first
    return None


if __name__ == "__main__":
    main()
