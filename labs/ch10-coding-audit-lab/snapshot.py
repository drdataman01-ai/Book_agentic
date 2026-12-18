"""Lab step 3: freeze the week's charts into the input tables.

    python snapshot.py                                 # batch B-2026-46, as of 2026-11-16 06:00
    python snapshot.py --as-of "2026-11-23 06:00:00" --batch B-2026-46-recheck

Reads the live chart through the EHR server (ehr_server.py, started over
stdio) and writes in_batches, in_encounters and in_passages. The agent will
read only these tables.
"""
import argparse
import asyncio
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))

from larkspur.pipeline import take_snapshot   # noqa: E402
from larkspur.warehouse import connect       # noqa: E402


async def main(args):
    wh = connect()
    if wh.scalar("SELECT COUNT(*) AS n FROM in_batches WHERE batch_id = @b", b=args.batch):
        raise SystemExit(f"Batch {args.batch} already exists; a snapshot is never overwritten. Use another --batch.")
    b = await take_snapshot(wh, args.batch, args.start, args.end, args.as_of)
    print(f"{args.batch}: {b['n_encounters']} stays discharged {args.start}..{args.end}, chart as of {args.as_of}; "
          f"{b['n_ready']} ready to code; {b['n_passages']:,} passages; batch hash {b['batch_sha256'][:12]}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--batch", default="B-2026-46")
    p.add_argument("--start", default="2026-11-09")
    p.add_argument("--end", default="2026-11-15")
    p.add_argument("--as-of", default="2026-11-16 06:00:00")
    asyncio.run(main(p.parse_args()))
