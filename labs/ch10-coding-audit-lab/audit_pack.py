"""Lab step 6: test every control on the production run and write the evidence pack.

    python audit_pack.py                 # the last production run
    python audit_pack.py --run R-...

Writes evidence/README.md (control, objective, owner, test, result) and one
CSV per control, then the run's quality figures: how the coders treated the
agent's lines, coder minutes, and what an external DRG-validation audit
would find, using the answer key as the auditor's opinion.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))

from larkspur.coder import MINUTES_FROM_SCRATCH, MINUTES_PER_CHANGE, MINUTES_TO_REVIEW   # noqa: E402
from larkspur.grouper import BASE_RATE, group                                           # noqa: E402
from larkspur.verify import verify_releases, verify_run                                 # noqa: E402
from larkspur.warehouse import connect, sql                                             # noqa: E402
from review import last_run                                                             # noqa: E402

OUT = LAB / "evidence"
CONTROLS = [
    ("C1", "Every stay in the batch comes out once: coded or excepted", "HIM director",
     "c1_reconcile", "Reconcile in_encounters with out_suggestions and out_exceptions"),
    ("C2", "Every cited passage exists in that stay's frozen chart", "HIM director",
     "c2_grounding", "Join passed lines' evidence to in_passages"),
    ("C3", "Every passed code is documented by a provider", "Coding compliance",
     "c3_provider_source", "Require one provider-authored passage per passed line"),
    ("C4", "Every passed code is billable in the code set in force", "Coding standards",
     "c4_valid_codes", "Join passed lines to ref_code_set for the run's version"),
    ("C5", "Input and output tables unchanged since the run", "Internal audit",
     None, "Recompute snapshot, batch, row and output hashes; compare with the manifest"),
    ("C6", "Coders act only on real lines; added codes cite the chart", "HIM director",
     "c6_coder_actions", "Join coder_actions to out_suggestions and in_passages"),
    ("C7", "Billing received exactly what the record says", "Revenue integrity",
     None, "Derive final codes from coder_actions; compare with billing_releases"),
]


def write_csv(name: str, rows: list[dict]):
    with (OUT / name).open("w", newline="") as f:
        if not rows:
            f.write("no rows\n")
            return
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main(args):
    wh = connect()
    run_id = args.run or last_run()
    OUT.mkdir(exist_ok=True)
    run = wh.query("SELECT * FROM out_runs WHERE run_id = @r", r=run_id)[0]
    results = []
    for cid, objective, owner, query, test in CONTROLS:
        if query:
            rows = wh.query(sql(query), run_id=run_id)
            write_csv(f"{cid}_{query}.csv", rows)
            result = "Pass: no exceptions" if not rows else f"FAIL: {len(rows)} rows"
        elif cid == "C5":
            v = verify_run(wh, run_id)
            write_csv("C5_integrity.csv", [{"problem": p} for p in v["problems"]])
            result = (f"Pass: {v['stays']} snapshots and {v['lines']} lines match their hashes" if v["ok"]
                      else f"FAIL: {len(v['problems'])} problems")
        else:
            v = verify_releases(wh, run_id)
            write_csv("C7_releases.csv", [{"problem": p} for p in v["problems"]])
            result = f"Pass: {v['released']} releases match the record" if v["ok"] else f"FAIL: {len(v['problems'])}"
        results.append((cid, objective, owner, test, result))

    # Quality: how coders treated the agent's lines
    agree = wh.query(sql("agreement"), run_id=run_id)
    write_csv("Q1_agreement_by_code.csv", agree)
    lines = sum(r["lines"] for r in agree)
    kept = sum(r["accepted"] + r["resequenced"] for r in agree)
    adds = wh.query("SELECT reason_code, COUNT(*) AS n FROM coder_actions WHERE run_id = @r AND action = 'add' "
                    "GROUP BY reason_code ORDER BY n DESC", r=run_id)
    blocked = wh.query("SELECT failures, COUNT(*) AS n FROM out_suggestions WHERE run_id = @r AND status = 'blocked' "
                       "GROUP BY failures ORDER BY n DESC", r=run_id)
    excs = wh.query("SELECT reason, COUNT(*) AS n FROM out_exceptions WHERE run_id = @r GROUP BY reason", r=run_id)
    # External audit, with the answer key as the auditor's opinion
    key = json.loads((LAB / "data" / "answer_key.json").read_text())
    rel = wh.query("SELECT encounter_id, principal, codes, weight FROM billing_releases WHERE run_id = @r", r=run_id)
    over, under, delta, rebill = [], [], 0.0, []
    for b in rel:
        g = key[b["encounter_id"]]["at_coding"]
        right = group(g["principal"], g["secondary"])["weight"]
        if abs(b["weight"] - right) > 1e-9:
            (over if b["weight"] > right else under).append(b["encounter_id"])
            delta += (b["weight"] - right) * BASE_RATE
        c = key[b["encounter_id"]]["complete_chart"]
        if sorted(c["secondary"]) != sorted(g["secondary"]):
            rebill.append(b["encounter_id"])
    write_csv("Q2_audit_findings.csv", [{"encounter_id": e, "finding": "overpaid"} for e in over]
              + [{"encounter_id": e, "finding": "underpaid"} for e in under])
    stays = len(rel)
    changes = wh.scalar("SELECT COUNT(*) AS n FROM coder_actions WHERE run_id = @r AND action <> 'accept'", r=run_id)
    scratch = sum(1 for e in excs if e["reason"] != "NOT_READY" for _ in range(e["n"]))
    minutes = (stays - scratch) * MINUTES_TO_REVIEW + scratch * MINUTES_FROM_SCRATCH + MINUTES_PER_CHANGE * (
        changes - wh.scalar("SELECT COUNT(*) AS n FROM coder_actions WHERE run_id = @r AND reason_code = "
                            "'CODED_FROM_CHART'", r=run_id))
    accuracy = 100 * (stays - len(over) - len(under)) / stays

    md = [f"# Controls evidence pack: {run_id}", "",
          f"Batch {run['batch_id']}; agent {run['agent']}, model {run['model']}, prompt {run['prompt_version']}, "
          f"{run['checks_version']}, code set {run['code_set']}. Warehouse: {wh.name}.", "",
          "| Control | Objective | Owner | Test | Result |", "|---|---|---|---|---|"]
    md += [f"| {c} | {o} | {w} | {t} | {r} |" for c, o, w, t, r in results]
    md += ["", "## How the run went", "",
           f"- {run['n_in']} stays in; {run['n_coded']} coded by the agent, {run['n_exceptions']} exceptions "
           f"({', '.join(str(e['reason']) + ' ' + str(e['n']) for e in excs)}).",
           f"- {run['n_lines']} lines proposed; {run['n_blocked']} blocked by the checks: "
           + "; ".join(f"{b['failures']} {b['n']}" for b in blocked) + ".",
           f"- Coders kept {kept} of {lines} passed lines ({100 * kept / lines:.1f}%) and added "
           + ", ".join(f"{a['n']} ({a['reason_code']})" for a in adds) + ".",
           f"- Coder time: {minutes / stays:.1f} minutes per stay, against {MINUTES_FROM_SCRATCH:.0f} from scratch.",
           f"- External audit against the answer key: {stays} stays, {len(over)} overpaid and {len(under)} underpaid "
           f"({accuracy:.1f}% grouped correctly); net {'over' if delta >= 0 else 'under'}payment ${abs(delta):,.0f}.",
           f"- Charts that changed after coding and need a rebill review: {len(rebill)} (see recall.py)."]
    (OUT / "README.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--run")
    main(p.parse_args())
