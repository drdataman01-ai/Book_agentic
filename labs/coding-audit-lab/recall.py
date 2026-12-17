"""Lab step 9: two questions an auditor asks after the fact, answered from the tables.

    python recall.py
    python recall.py --as-of "2026-11-23 06:00:00"

1. Recall. Compliance learns that prompt v1 sometimes codes sepsis that a
   physician later ruled out. Which released stays have sepsis as principal
   while their FROZEN chart says it was ruled out? (sql/recall_ruled_out_sepsis.sql)
2. Changed charts. Which stays' charts changed after they were coded? The
   snapshot job's hashes make this one comparison: read each chart again
   through the EHR server, hash it, and compare with in_encounters.

Writes evidence/recall.md.
"""
import argparse
import asyncio
import json
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))

from larkspur.grouper import BASE_RATE, group             # noqa: E402
from larkspur.hashing import snapshot_hash                # noqa: E402
from larkspur.pipeline import passages_of, read_charts    # noqa: E402
from larkspur.warehouse import connect, sql               # noqa: E402
from review import last_run                               # noqa: E402


async def main(args):
    wh = connect()
    run_id = args.run or last_run()
    run = wh.query("SELECT * FROM out_runs WHERE run_id = @r", r=run_id)[0]
    batch = wh.query("SELECT * FROM in_batches WHERE batch_id = @b", b=run["batch_id"])[0]
    md = [f"# Recall and changed charts: {run_id}", ""]

    hits = wh.query(sql("recall_ruled_out_sepsis"))
    hits = [h for h in hits if h.get("released_at") is not None]
    total = 0.0
    md += ["## 1. Released with sepsis as principal, though the frozen chart rules it out", ""]
    for h in hits:
        rest = h["codes"].split("|")[1:]
        right_principal = "J18.9" if "J18.9" in rest else rest[0]
        right = group(right_principal, [c for c in rest if c != right_principal])["weight"]
        over = (h["weight"] - right) * BASE_RATE
        total += over
        md.append(f"- {h['encounter_id']} (prompt {h['prompt_version']}): billed {h['codes']} in {h['group_id']}; "
                  f"{h['passage_id']} says: \"{h['text'][:110]}...\" Overpayment about ${over:,.0f}.")
    md += ["", f"{len(hits)} stays to correct and rebill; about ${total:,.0f} to refund." if hits else "None found.", ""]

    _, charts = await read_charts(str(batch["discharge_from"]), str(batch["discharge_to"]), args.as_of)
    stored = {r["encounter_id"]: r for r in wh.query(
        "SELECT encounter_id, snapshot_sha256, ready FROM in_encounters WHERE batch_id = @b", b=run["batch_id"])}
    changed = []
    for enc, docs in charts:
        old = stored[enc["encounter_id"]]
        if snapshot_hash(enc, passages_of(docs)) != old["snapshot_sha256"]:
            new = [d for d in docs if d["signed_at"] > str(batch["as_of"])[:19]]
            changed.append((enc["encounter_id"], old["ready"], new))
    md += [f"## 2. Charts that changed between {str(batch['as_of'])[:19]} and {args.as_of}", ""]
    for eid, ready, new in changed:
        what = ", ".join(f"{d['doc_type']} signed {d['signed_at']}" for d in new)
        action = "rebill review: coded before this was signed" if ready else "now ready to code"
        md.append(f"- {eid}: {what}. Action: {action}.")
    md += ["", f"{len(changed)} charts changed: {sum(r for _, r, _ in changed)} already coded and released "
               f"(rebill review), {sum(not r for _, r, _ in changed)} waiting for their discharge summary."]
    (LAB / "evidence").mkdir(exist_ok=True)
    (LAB / "evidence" / "recall.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--run")
    p.add_argument("--as-of", default="2026-11-23 06:00:00")
    asyncio.run(main(p.parse_args()))
