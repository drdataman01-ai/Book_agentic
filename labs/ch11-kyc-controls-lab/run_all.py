"""Lab steps 3 and 4: run the 300 applications, writing every action to the audit trail.

    python run_all.py                    # offline stand-in models
    python run_all.py --model gemini     # the pinned Gemini model (kestrel/.env)

Writes runs/trail.jsonl (the hash-chained audit trail), runs/outcomes.json (the
account system's own record of each outcome), runs/files.json (each case file,
with the memo) -- the inputs to evidence_pack.py.
"""
import argparse
import asyncio
import json
import logging
import sys
from collections import Counter
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))

from kestrel.pipeline import Onboarding   # noqa: E402


def load_applications(limit=None):
    apps = [json.loads(l) for l in (LAB / "data/applications.jsonl").open()]
    return apps[:limit] if limit else apps


async def main(args):
    logging.getLogger("google_adk").setLevel(logging.ERROR)
    if args.model == "gemini":
        from dotenv import load_dotenv
        load_dotenv(LAB / "kestrel" / ".env")
        models = {}
    else:
        from offline_models import offline_models
        models = offline_models()
    apps = load_applications(args.limit)
    async with Onboarding(models) as ob:
        for i, app in enumerate(apps, 1):
            await ob.run(app)
            if i % 50 == 0:
                print(f"  {i}/{len(apps)} applications")
    out = LAB / "runs"
    out.mkdir(exist_ok=True)
    (out / "trail.jsonl").write_text("".join(json.dumps(e) + "\n" for e in ob.trail))
    (out / "outcomes.json").write_text(json.dumps(ob.outcomes, indent=1) + "\n")
    (out / "files.json").write_text(json.dumps(ob.files, default=str) + "\n")
    routes = Counter(f["route"] for f in ob.files.values())
    print(f"{len(apps)} applications: {dict(Counter(ob.outcomes.values()))}; routed {dict(routes)}; "
          f"{len(ob.trail):,} audit entries -> runs/trail.jsonl")
    return ob


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=["offline", "gemini"], default="offline")
    parser.add_argument("--limit", type=int)
    asyncio.run(main(parser.parse_args()))
