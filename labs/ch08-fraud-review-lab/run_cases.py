"""Lab step 3: write case summaries for 300 test cases and measure faithfulness.

    python run_cases.py                    # offline stand-in model
    python run_cases.py --model gemini     # the pinned Gemini model (case_agent/.env)
    python run_cases.py --limit 20 -v      # a quick look, printing each summary

The 300 cases are flagged transactions from months 13-15 in the review band
(the top 0.4% of scores). For each, the case agent writes a summary; the
faithfulness guardrail (Listing 8.2) checks every cited factor against the
attributions recorded at authorization. A failing summary goes back to the
agent once with the specific gaps (bounded reflection, Section 8.4); if it
still fails, it is shown to the analyst with a warning. A second check looks
for full card numbers and names. Results go to runs/cases.jsonl.
"""
import argparse
import asyncio
import json
import logging
import re
import sys
import time
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))

from northgate import store                                      # noqa: E402
from northgate.faithfulness import check_explanation, top_factors  # noqa: E402

PAN = re.compile(r"\b(?:\d[ -]?){13,19}\b")
NAMES = re.compile(r"\b(Mr|Mrs|Ms|Dr)\.? [A-Z][a-z]+")


def review_cases(n: int = 300, seed: int = 15) -> list[int]:
    t, d = store.transactions(), store.decisions()
    explained = set(d["explained_txn_id"].tolist())
    ids = d["txn_id"]
    month = t["month"][[t["index"][int(x)] for x in ids]]
    in_test = (month >= 13) & (month <= 15)
    cut = np.quantile(d["score"][in_test], 0.996)
    band = [int(x) for x in ids[in_test & (d["score"] >= cut)] if int(x) in explained]
    rng = np.random.default_rng(seed)
    return sorted(rng.choice(band, size=min(n, len(band)), replace=False).tolist())


def pii_problems(text: str) -> list[str]:
    out = []
    if PAN.search(text):
        out.append("contains what looks like a full card number")
    if NAMES.search(text):
        out.append("contains what looks like a person's name")
    return out


async def summarize(runner, txn: int) -> dict:
    from google.genai import types
    session = await runner.session_service.create_session(app_name="cases", user_id="analyst-queue")
    calls = 0

    async def ask(text: str) -> str:
        nonlocal calls
        final = ""
        async for event in runner.run_async(user_id="analyst-queue", session_id=session.id,
                                            new_message=types.Content(role="user", parts=[types.Part(text=text)])):
            for part in event.content.parts if event.content else []:
                calls += bool(part.function_call)
                if part.text and event.author == "case_agent":
                    final = part.text
        return final

    attributions = store.attributions(txn)
    t0 = time.time()
    first = await ask(f"Prepare the case summary for flagged transaction {txn}.")
    problems_first = check_explanation(first, attributions)
    final, problems = first, problems_first
    if problems_first:                              # one round of reflection, aimed at the gaps
        final = await ask("Your summary failed the faithfulness check: " + "; ".join(problems_first)
                          + ". Rewrite the whole summary once, citing only the model's top factors "
                            f"for transaction {txn}.")
        problems = check_explanation(final, attributions)
    t = store.transactions()
    return {"txn_id": txn, "is_fraud": bool(t["is_fraud"][t["index"][txn]]),
            "top_factors": sorted(top_factors(attributions)), "first_draft_problems": problems_first,
            "regenerated": bool(problems_first), "final_problems": problems,
            "shown_with_warning": bool(problems), "pii_problems": pii_problems(final),
            "tool_calls": calls, "seconds": round(time.time() - t0, 2), "summary": final}


async def main(args):
    logging.getLogger("google_adk").setLevel(logging.ERROR)
    from google.adk.runners import InMemoryRunner
    from case_agent.agent import make_agent
    if args.model == "gemini":
        from dotenv import load_dotenv
        load_dotenv(LAB / "case_agent" / ".env")
        agent = make_agent()
    else:
        from offline_model import CaseWriter
        agent = make_agent(CaseWriter(model="offline"))
    runner = InMemoryRunner(agent=agent, app_name="cases")
    cases = review_cases()[: args.limit or None]
    out = LAB / "runs" / f"cases-{args.model}.jsonl"
    out.parent.mkdir(exist_ok=True)
    records = []
    with open(out, "w") as f:
        for i, txn in enumerate(cases, 1):
            rec = await summarize(runner, txn)
            records.append(rec)
            f.write(json.dumps(rec) + "\n")
            if args.verbose:
                print(f"--- {txn} ({'fraud' if rec['is_fraud'] else 'legitimate'}); top factors "
                      f"{rec['top_factors']}; first draft {rec['first_draft_problems'] or 'ok'}\n{rec['summary']}\n")
            elif i % 50 == 0:
                print(f"  {i}/{len(cases)} summaries")
    n = len(records)
    first_ok = sum(not r["first_draft_problems"] for r in records)
    final_ok = sum(not r["final_problems"] for r in records)
    print(f"\n{n} case summaries ({sum(r['is_fraud'] for r in records)} on transactions later confirmed as fraud)")
    print(f"  faithful on the first draft          {first_ok}/{n} ({first_ok / n:.1%})")
    print(f"  faithful after one regeneration      {final_ok}/{n} ({final_ok / n:.1%})   target >= 99%")
    print(f"  shown to the analyst with a warning  {n - final_ok}")
    print(f"  summaries with a card number or name {sum(bool(r['pii_problems']) for r in records)}   target 0")
    print(f"  tool calls per summary               {np.mean([r['tool_calls'] for r in records]):.1f} (max {max(r['tool_calls'] for r in records)})")
    print(f"  -> {out.relative_to(LAB)}")
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=["offline", "gemini"], default="offline")
    parser.add_argument("--limit", type=int)
    parser.add_argument("-v", "--verbose", action="store_true")
    asyncio.run(main(parser.parse_args()))
