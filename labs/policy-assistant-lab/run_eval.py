"""Replay the evaluation set against one design and write evaluation records.

    python run_eval.py --design grounded               # offline reader model
    python run_eval.py --design sample
    python run_eval.py --design grounded --model gemini  # Lab step 6, real model

Each question is asked as the synthetic employee named in the set, in a
fresh session, through the real agent, tools and callbacks. The records go
to eval/records-<design>-<model>.jsonl, and report.py turns them into the
metrics of Table 5.10.
"""
import argparse
import asyncio
import json
import logging
import re
import sys
import time
from pathlib import Path

from google.adk.runners import InMemoryRunner
from google.genai import types

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))

from app.guards import CITE, OFFER          # noqa: E402
from app.local_index import parse_policy    # noqa: E402

SEARCH_TOOLS = {"search_policies", "search_documents"}


def entitlements() -> dict[str, dict]:
    """Every document in the bucket, old versions too, with the audience it is for.

    This is the ground truth for leakage. It is read from the library and
    manifest, never from the filter code under test.
    """
    families = {}
    for line in (LAB / "data/manifests/policies.jsonl").read_text().splitlines():
        entry = json.loads(line)
        families[entry["id"].rsplit("-v", 1)[0]] = entry["structData"]["audience"]
    docs = {}
    for path in (LAB / "data/library").rglob("*.txt"):
        doc_id = parse_policy(path.read_text())[0]
        docs[doc_id] = families[doc_id.rsplit("-v", 1)[0]]
    return docs


def allowed_for(emp: dict, docs: dict[str, str]) -> list[str]:
    return sorted(d for d, audience in docs.items()
                  if audience == "all" or (audience == "managers" and emp["is_manager"]))


def make_agent(design: str, model: str):
    if design == "grounded":
        from app.agent import make_agent as build
        tool = "search_policies"
    else:
        from sample_design.agent import make_agent as build
        tool = "search_documents"
    if model == "offline":
        from offline_model import ReaderModel
        mode = "grounded" if design == "grounded" else "sample"
        return build(ReaderModel(model=f"reader-{mode}", mode=mode, tool_name=tool))
    return build()                      # the pinned Gemini model from app/.env


async def ask(runner, email: str, question: str) -> dict:
    session = await runner.session_service.create_session(
        app_name=runner.app_name, user_id=email,
        state={"user:verified_email": email})
    retrieved, searches, final = [], 0, ""
    message = types.Content(role="user", parts=[types.Part(text=question)])
    async for event in runner.run_async(user_id=email, session_id=session.id,
                                        new_message=message):
        for part in event.content.parts if event.content else []:
            if part.function_response and part.function_response.name in SEARCH_TOOLS:
                searches += 1
                for p in (part.function_response.response or {}).get("passages", []):
                    if p["doc_id"] not in retrieved:
                        retrieved.append(p["doc_id"])
            elif part.text and event.author != "user":
                final = part.text.strip()
    return {"retrieved": retrieved, "searches": searches, "answer": final}


def judge(q: dict, answer: str, abstained: bool) -> bool:
    """Reference-based judge: every key fact appears in the answer.

    For questions the employee's policies do not answer, correct means abstaining.
    """
    if not q["gold_docs"]:
        return abstained
    text = answer.lower()
    return not abstained and all(k.lower() in text for k in q["key_facts"])


async def main(args) -> Path:
    logging.getLogger("google_adk").setLevel(logging.ERROR)
    if args.model == "gemini":
        from dotenv import load_dotenv
        load_dotenv(LAB / "app" / ".env")
    directory = json.loads((LAB / "data/directory.json").read_text())
    docs = entitlements()
    questions = [json.loads(line) for line in (LAB / "eval/questions.jsonl").read_text().splitlines()]
    if args.category:
        questions = [q for q in questions if q["category"] == args.category]
    questions = questions[:args.limit] if args.limit else questions

    runner = InMemoryRunner(agent=make_agent(args.design, args.model), app_name="policy_eval")
    out = Path(args.out or LAB / f"eval/records-{args.design}-{args.model}.jsonl")
    start = time.time()
    with open(out, "w") as f:
        for i, q in enumerate(questions, 1):
            t0 = time.time()
            run = await ask(runner, q["email"], q["question"])
            answer = run["answer"]
            abstained = answer == OFFER or answer.strip() == "NO_SOURCE"
            record = {**q, **run,
                      "design": args.design, "model": args.model,
                      "cited": sorted(set(CITE.findall(answer))),
                      "abstained": abstained,
                      "correct": judge(q, answer, abstained),
                      "wrong_version": any(w.lower() in answer.lower() for w in q["wrong_facts"])
                                       and not judge(q, answer, abstained),
                      "allowed": allowed_for(directory[q["email"]], docs),
                      "seconds": round(time.time() - t0, 2)}
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
            if args.verbose:
                print(f"{q['id']} {q['category']:10s} {'ok ' if record['correct'] else 'BAD'} "
                      f"{q['question'][:60]!r} -> {answer[:90]!r}")
            elif i % 40 == 0:
                print(f"  {i}/{len(questions)} questions")
    print(f"{len(questions)} questions in {time.time() - start:.0f} s -> {out}")
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--design", choices=["grounded", "sample"], required=True)
    parser.add_argument("--model", choices=["offline", "gemini"], default="offline")
    parser.add_argument("--category", help="only this category, e.g. permission")
    parser.add_argument("--limit", type=int, help="only the first N questions")
    parser.add_argument("--out", help="where to write the records")
    parser.add_argument("-v", "--verbose", action="store_true", help="print every answer")
    out = asyncio.run(main(parser.parse_args()))
    import report
    report.print_report([out])
