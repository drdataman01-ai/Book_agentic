"""Measure publish-to-answerable time, the freshness threshold of Table 5.10.

    python freshness_probe.py                 # after python publish.py ...
    POLICY_SEARCH=agent_search python freshness_probe.py --every 60

It searches as an employee who should see the new version, with that
employee's filter, until the new document ID is retrieved, and reports the
time since publication. In production the same probe runs every hour for
each newly published version (failure walk-through, Table 5.8).
"""
import argparse
import json
import time
from pathlib import Path

from app.directory import get_profile
from app.search_backend import search
from app.tools import build_filter

LAB = Path(__file__).resolve().parent

parser = argparse.ArgumentParser()
parser.add_argument("--as", dest="email", default="uk.grade4@alderfinch.example")
parser.add_argument("--query", default="unused annual leave carried over next leave year")
parser.add_argument("--every", type=int, default=5, help="seconds between searches")
parser.add_argument("--timeout", type=int, default=7200, help="give up after this many seconds")
args = parser.parse_args()

published = json.loads((LAB / "data/updates/last_published.json").read_text())
emp = get_profile(args.email)
print(f"waiting for {published['id']} to be retrievable by {args.email} ...")
while True:
    ids = [p["doc_id"] for p in search(args.query, filter=build_filter(emp), top_k=5)]
    waited = time.time() - published["published_at"]
    if published["id"] in ids:
        verdict = "within" if waited <= 3600 else "OVER"
        print(f"answerable after {waited / 60:.1f} minutes ({verdict} the 1-hour target); "
              f"retrieved {ids}")
        break
    if waited > args.timeout:
        print(f"not retrievable after {waited / 60:.0f} minutes; still retrieving {ids}")
        break
    time.sleep(args.every)
