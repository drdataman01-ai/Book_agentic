"""Lab step 8: replay a candidate prompt on the SAME frozen batch, and decide.

    python replay.py                   # candidate prompt v2 against the last production run
    python replay.py --prompt v1       # the production prompt again: is the output reproducible?

Runs the candidate on the production run's batch (purpose "replay", so no
coder ever sees it), then compares the two output tables: which codes the
candidate adds or drops, how often each run agrees with the answer key, and
how the expected case mix moves. Applies the release rule written before the
replay, and writes evidence/replay_<prompt>.md.
"""
import argparse
import asyncio
import json
import logging
import sys
from collections import Counter, defaultdict
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))

from larkspur.grouper import BASE_RATE, group        # noqa: E402
from larkspur.pipeline import run_coding             # noqa: E402
from larkspur.warehouse import connect, sql          # noqa: E402
from review import last_run                          # noqa: E402
from run_coding import model_for                     # noqa: E402

# The release rule, agreed with coding compliance BEFORE the replay was run.
RULE = ["Controls C1-C5 pass on the candidate's output",
        "Code-level precision against the answer key does not fall",
        "Expected case-mix index moves by less than 1%; a larger move needs coding compliance to review the stays behind it"]


def passed_lines(wh, run_id):
    out = defaultdict(lambda: {"principal": None, "secondary": []})
    for r in wh.query("SELECT encounter_id, code, role FROM out_suggestions WHERE run_id = @r AND status = 'passed'",
                      r=run_id):
        if r["role"] == "principal":
            out[r["encounter_id"]]["principal"] = r["code"]
        else:
            out[r["encounter_id"]]["secondary"].append(r["code"])
    return out


def score(lines, key):
    tp = fp = fn = 0
    weights = []
    for eid, l in lines.items():
        g = key[eid]["at_coding"]
        gold = {g["principal"], *g["secondary"]}
        mine = {l["principal"], *l["secondary"]} - {None}
        tp, fp, fn = tp + len(mine & gold), fp + len(mine - gold), fn + len(gold - mine)
        if l["principal"]:
            weights.append(group(l["principal"], l["secondary"])["weight"])
    gold_w = [group(key[e]["at_coding"]["principal"], key[e]["at_coding"]["secondary"])["weight"] for e in lines]
    return {"precision": 100 * tp / (tp + fp), "recall": 100 * tp / (tp + fn), "false_codes": fp,
            "cmi": sum(weights) / len(weights), "gold_cmi": sum(gold_w) / len(gold_w), "stays": len(weights)}


async def main(args):
    logging.getLogger("google_adk").setLevel(logging.ERROR)
    wh = connect()
    base = args.base or last_run()
    batch_id = wh.query("SELECT batch_id FROM out_runs WHERE run_id = @r", r=base)[0]["batch_id"]
    m = await run_coding(wh, batch_id, args.prompt, model_for(args.model, args.prompt), purpose="replay")
    cand = m["run_id"]
    (LAB / "runs").mkdir(exist_ok=True)
    (LAB / "runs" / "last_replay_run.txt").write_text(cand + "\n")
    key = json.loads((LAB / "data" / "answer_key.json").read_text())
    diff = wh.query(sql("diff_runs"), base_run=base, candidate_run=cand)
    s_base, s_cand = score(passed_lines(wh, base), key), score(passed_lines(wh, cand), key)
    controls = {q: len(wh.query(sql(q), run_id=cand)) for q in
                ("c1_reconcile", "c2_grounding", "c3_provider_source", "c4_valid_codes")}
    from larkspur.verify import verify_run
    controls["c5_integrity"] = len(verify_run(wh, cand)["problems"])
    blocked = wh.query("SELECT failures, COUNT(*) AS n FROM out_suggestions WHERE run_id = @r AND status = 'blocked' "
                       "GROUP BY failures ORDER BY n DESC", r=cand)
    shift = 100 * (s_cand["cmi"] - s_base["cmi"]) / s_base["cmi"]
    checks = [all(v == 0 for v in controls.values()),
              s_cand["precision"] >= s_base["precision"] - 1e-9,
              abs(shift) < 1.0]
    decision = "RELEASE" if all(checks) else "DO NOT RELEASE"
    by_change = Counter((d["change"], d["code"]) for d in diff)
    md = [f"# Replay of prompt {args.prompt} against {base}", "",
          f"Candidate run {cand}, same batch {batch_id} (input hash {m['input_sha256'][:12]}).", "",
          "| | Production | Candidate |", "|---|---|---|",
          f"| Prompt | {base.split('-')[-2]} | {args.prompt} |",
          f"| Precision against the answer key | {s_base['precision']:.1f}% | {s_cand['precision']:.1f}% |",
          f"| Recall against the answer key | {s_base['recall']:.1f}% | {s_cand['recall']:.1f}% |",
          f"| Passed codes the answer key does not support | {s_base['false_codes']} | {s_cand['false_codes']} |",
          f"| Expected case-mix index (answer key: {s_base['gold_cmi']:.4f}) | {s_base['cmi']:.4f} | {s_cand['cmi']:.4f} |",
          "", f"Case-mix shift: {shift:+.2f}%, worth about ${(s_cand['cmi'] - s_base['cmi']) * BASE_RATE * s_cand['stays']:,.0f} "
          f"on this week's {s_cand['stays']} stays.", "",
          "Codes the candidate adds (+) or drops (-) among passed lines:", ""]
    md += [f"- {'+' if ch == 'added' else '-'} {code}: {n} stays" for (ch, code), n in by_change.most_common()] or ["- none"]
    md += ["", "Blocked by the checks in the candidate run: "
           + ("; ".join(f"{b['failures']} {b['n']}" for b in blocked) or "none"), "",
           "Release rule, written before the replay:", ""]
    md += [f"{i}. {r}: {'met' if ok else 'NOT MET'}" for i, (r, ok) in enumerate(zip(RULE, checks), 1)]
    md += ["", f"**Decision: {decision}.**"]
    (LAB / "evidence").mkdir(exist_ok=True)
    (LAB / "evidence" / f"replay_{args.prompt}.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--prompt", default="v2", choices=["v1", "v2"])
    p.add_argument("--base", help="the production run to compare with (default: the last one)")
    p.add_argument("--model", default="offline", choices=["offline", "gemini"])
    asyncio.run(main(p.parse_args()))
