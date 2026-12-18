"""Lab step 7: reconstruct one stay's coding from the tables alone.

    python reconstruct.py E-10063
    python reconstruct.py E-10063 --run R-...

Answers the auditor's question "why was this claim coded this way?" with the
six kinds of evidence of Chapter 3: who the work was for, what was read (with
its hash, checked now), which model, prompt and code set, every tool call,
every decision a person made, and what was sent to billing. Writes
evidence/reconstruct_<encounter>.md.
"""
import argparse
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))

from larkspur.hashing import snapshot_hash         # noqa: E402
from larkspur.warehouse import connect, sql        # noqa: E402
from review import last_run                        # noqa: E402


def reconstruct(wh, eid: str, run_id: str) -> str:
    run = wh.query("SELECT * FROM out_runs WHERE run_id = @r", r=run_id)[0]
    enc = wh.query("SELECT * FROM in_encounters WHERE batch_id = @b AND encounter_id = @e",
                   b=run["batch_id"], e=eid)[0]
    batch = wh.query("SELECT * FROM in_batches WHERE batch_id = @b", b=run["batch_id"])[0]
    ps = wh.query("SELECT * FROM in_passages WHERE batch_id = @b AND encounter_id = @e ORDER BY passage_id",
                  b=run["batch_id"], e=eid)
    ok = snapshot_hash(enc, ps) == enc["snapshot_sha256"]
    lines = wh.query(sql("reconstruct_lines"), run_id=run_id, encounter_id=eid)
    cited = {pid.strip() for l in lines for pid in (l["evidence"] or "").split(",")}
    tools = wh.query("SELECT seq, tool, arguments, result FROM out_tool_calls WHERE run_id = @r AND encounter_id = @e "
                     "ORDER BY seq", r=run_id, e=eid)
    adds = wh.query("SELECT code, role, reason_code, evidence_passage_id, coder_ref FROM coder_actions "
                    "WHERE run_id = @r AND encounter_id = @e AND action = 'add' ORDER BY code", r=run_id, e=eid)
    exc = wh.query("SELECT reason, detail FROM out_exceptions WHERE run_id = @r AND encounter_id = @e", r=run_id, e=eid)
    rel = wh.query("SELECT * FROM billing_releases WHERE run_id = @r AND encounter_id = @e", r=run_id, e=eid)
    md = [f"# Reconstruction of {eid}", "",
          "## 1. The request and who it was for",
          f"{enc['facility']}; admitted {enc['admit_at']}, discharged {enc['discharge_at']}; {enc['payer_class']}; "
          f"patient {enc['patient_ref']}. Coded in batch {batch['batch_id']} (stays discharged "
          f"{batch['discharge_from']} to {batch['discharge_to']}).", "",
          "## 2. What was read, and whether it has changed since",
          f"The chart as of {batch['as_of']}, read through {batch['source']}: {enc['n_documents']} documents, "
          f"{enc['n_passages']} passages. Stored hash {enc['snapshot_sha256'][:16]}...; recomputed now: "
          f"{'MATCHES' if ok else 'DOES NOT MATCH'}.", ""]
    md += [f"- {'**' if p['passage_id'] in cited else ''}[{p['passage_id']}]{'**' if p['passage_id'] in cited else ''} "
           f"{p['doc_type']}, {p['author_role']}: {p['text']}" for p in ps]
    md += ["", "## 3. Model, instructions and rules in force",
           f"Run {run_id} ({run['purpose']}): {run['agent']}, model {run['model']}, prompt {run['prompt_version']}, "
           f"{run['checks_version']}, code set {run['code_set']}. Manifest output hash {run['output_sha256'][:16]}...", "",
           "## 4. Every tool call"]
    md += [f"{t['seq']}. {t['tool']}({t['arguments']}) -> {t['result']}" for t in tools] or ["None."]
    md += ["", "## 5. What the agent proposed, what the checks found and what the coder did", "",
           "| Line | Code | Role | Checks | Evidence | Coder |", "|---|---|---|---|---|---|"]
    md += [f"| {l['line_no']} | {l['code']} | {l['role']} | {l['status']}{' (' + l['failures'] + ')' if l['failures'] else ''} "
           f"| {l['evidence']} | {l['coder_action'] or '-'}{' ' + l['coder_reason'] if l['coder_reason'] else ''} "
           f"({l['coder'] or '-'}) |" for l in lines]
    if exc:
        md += ["", "Exceptions: " + "; ".join(f"{e['reason']} {e['detail'] or ''}" for e in exc)]
    md += [""] + [f"- Coder {a['coder_ref']} added {a['code']} ({a['role']}), {a['reason_code']}, citing "
                  f"{a['evidence_passage_id']}" for a in adds]
    md += ["", "## 6. What was sent to billing"]
    md += [f"{r['codes']}: group {r['group_id']}, weight {r['weight']}, released {r['released_at']} by "
           f"{r['released_by']} (codes hash {r['codes_sha256'][:16]}...)" for r in rel] or ["Not released."]
    return "\n".join(md) + "\n"


def main(args):
    wh = connect()
    run_id = args.run or last_run()
    text = reconstruct(wh, args.encounter, run_id)
    (LAB / "evidence").mkdir(exist_ok=True)
    (LAB / "evidence" / f"reconstruct_{args.encounter}.md").write_text(text)
    print(text)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("encounter")
    p.add_argument("--run")
    main(p.parse_args())
