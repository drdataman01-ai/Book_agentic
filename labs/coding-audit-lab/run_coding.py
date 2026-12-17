"""Lab step 4: run the coding agent on a batch and write the output tables.

    python run_coding.py                         # prompt v1, offline stand-in model
    python run_coding.py --model gemini --limit 20   # the pinned Gemini model (larkspur/.env)

Writes out_suggestions, out_evidence, out_tool_calls and out_exceptions, then
the manifest row in out_runs, and prints the run ID that later steps use.
"""
import argparse
import asyncio
import logging
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))

from larkspur.pipeline import run_coding     # noqa: E402
from larkspur.warehouse import connect       # noqa: E402


def model_for(kind: str, prompt_version: str):
    if kind == "gemini":
        from dotenv import load_dotenv
        load_dotenv(LAB / "larkspur" / ".env")
        return None
    from offline_model import offline_model
    return offline_model(prompt_version)


async def main(args):
    logging.getLogger("google_adk").setLevel(logging.ERROR)
    wh = connect()
    m = await run_coding(wh, args.batch, args.prompt, model_for(args.model, args.prompt),
                         purpose=args.purpose, limit=args.limit)
    print(f"{m['run_id']}: {m['n_in']} stays -> {m['n_coded']} coded, {m['n_exceptions']} exceptions; "
          f"{m['n_lines']} lines, {m['n_blocked']} blocked by the checks; output hash {m['output_sha256'][:12]}")
    (LAB / "runs").mkdir(exist_ok=True)
    (LAB / "runs" / f"last_{args.purpose}_run.txt").write_text(m["run_id"] + "\n")
    return m


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--batch", default="B-2026-46")
    p.add_argument("--prompt", default="v1", choices=["v1", "v2"])
    p.add_argument("--model", default="offline", choices=["offline", "gemini"])
    p.add_argument("--purpose", default="production", choices=["production", "replay"])
    p.add_argument("--limit", type=int)
    asyncio.run(main(p.parse_args()))
