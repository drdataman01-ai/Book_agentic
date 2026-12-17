"""C5 and C7: recompute the hashes, and reconcile what billing received with the record.

verify_run recomputes, from what the warehouse returns now:
  - each stay's snapshot hash, from in_encounters and in_passages
  - the batch hash, and the run's input hash in its manifest
  - each output line's row hash, from out_suggestions and out_evidence
  - the run's output hash in its manifest
and reports every place where they differ. A changed row is found by its own
hash; a changed row whose hash was also recomputed is found by the manifest.
(A forger who also rewrites the manifest is stopped by keeping a copy of each
manifest somewhere the forger cannot write: Chapter 11's hash chain, or a
bucket with a retention lock.)

verify_releases derives every stay's final codes from coder_actions alone and
compares them with billing_releases.
"""
from collections import defaultdict

from .codeset import CODE_SET
from .hashing import (batch_hash, codes_string, output_hash, sha256, snapshot_hash, suggestion_hash)
from .warehouse import sql


def verify_run(wh, run_id: str, suggestions_table: str = "out_suggestions") -> dict:
    run = wh.query("SELECT * FROM out_runs WHERE run_id = @r", r=run_id)
    if not run:
        return {"ok": False, "problems": [f"no manifest for {run_id}"]}
    run = run[0]
    problems = []
    # input side
    encs = wh.query("SELECT * FROM in_encounters WHERE batch_id = @b", b=run["batch_id"])
    ps = defaultdict(list)
    for p in wh.query("SELECT * FROM in_passages WHERE batch_id = @b", b=run["batch_id"]):
        ps[p["encounter_id"]].append(p)
    hashes = []
    for e in encs:
        h = snapshot_hash(e, ps[e["encounter_id"]])
        hashes.append(h)
        if h != e["snapshot_sha256"]:
            problems.append(f"snapshot changed: {e['encounter_id']}")
    batch = wh.query("SELECT batch_sha256 FROM in_batches WHERE batch_id = @b", b=run["batch_id"])[0]
    if batch_hash(hashes) != batch["batch_sha256"]:
        problems.append(f"batch hash differs: {run['batch_id']}")
    if sha256(batch["batch_sha256"] + "|" + run["code_set"]) != run["input_sha256"]:
        problems.append("input hash in the manifest differs")
    # output side
    ev = defaultdict(list)
    for v in wh.query("SELECT encounter_id, line_no, passage_id FROM out_evidence WHERE run_id = @r", r=run_id):
        ev[(v["encounter_id"], v["line_no"])].append(v["passage_id"])
    sugg = wh.query(f"SELECT * FROM {suggestions_table} WHERE run_id = @r", r=run_id)
    for s in sugg:
        if suggestion_hash(s, ev[(s["encounter_id"], s["line_no"])]) != s["row_sha256"]:
            problems.append(f"row changed: {s['encounter_id']} line {s['line_no']} (now {s['code']})")
    excs = wh.query("SELECT * FROM out_exceptions WHERE run_id = @r", r=run_id)
    tools = wh.query("SELECT * FROM out_tool_calls WHERE run_id = @r", r=run_id)
    if output_hash(sugg, excs, tools) != run["output_sha256"]:
        problems.append("output hash in the manifest differs")
    if len(sugg) != run["n_lines"] or len(excs) != run["n_exceptions"]:
        problems.append(f"row counts differ from the manifest: {len(sugg)} lines, {len(excs)} exceptions")
    return {"ok": not problems, "problems": problems, "stays": len(encs), "lines": len(sugg)}


def verify_releases(wh, run_id: str) -> dict:
    final = defaultdict(lambda: {"principal": [], "secondary": []})
    for r in wh.query(sql("final_codes"), run_id=run_id):
        final[r["encounter_id"]][r["role"]].append(r["code"])
    problems = []
    released = wh.query("SELECT encounter_id, codes, codes_sha256 FROM billing_releases WHERE run_id = @r", r=run_id)
    seen = defaultdict(int)
    for b in released:
        seen[b["encounter_id"]] += 1
        f = final.get(b["encounter_id"])
        if not f or len(f["principal"]) != 1:
            problems.append(f"{b['encounter_id']}: released without exactly one principal in the record")
            continue
        codes = codes_string(f["principal"][0], f["secondary"])
        if codes != b["codes"] or sha256(codes) != b["codes_sha256"]:
            problems.append(f"{b['encounter_id']}: billing has {b['codes']}, the record says {codes}")
    problems += [f"{e}: released {n} times" for e, n in seen.items() if n > 1]
    problems += [f"{e}: coded but never released" for e in final if e not in seen]
    return {"ok": not problems, "problems": problems, "released": len(released)}
