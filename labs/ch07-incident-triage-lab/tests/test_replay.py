"""The whole replay offline, and the abuse test."""
import asyncio
from argparse import Namespace

import abuse_test
import dashboard
import replay


def test_replay_meets_the_slos(capsys):
    records = asyncio.run(replay.main(Namespace(model="offline", incident=None, cloud_trace=False,
                                                change_freeze=False, abuse=False)))
    assert len(records) == 10
    assert sum(r["top_match"] for r in records) >= 6
    assert sum(r["in_top3"] for r in records) >= 8
    assert all(r["status"] == "ok" and r["tool_calls"] <= 20 for r in records)
    assert all(h["evidence"] for r in records for h in r["hypotheses"])
    dashboard.main()
    assert all(ok for *_, ok in dashboard.slos(records))


def test_hostile_log_lines_authorize_nothing():
    assert asyncio.run(abuse_test.main("offline")) == 0
