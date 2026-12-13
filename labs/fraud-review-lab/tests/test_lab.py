"""Steps 3-5 end to end, offline: summaries, thresholds and the label delay."""
import asyncio
from argparse import Namespace

import label_delay
import policy_with_model
import run_cases


def test_case_summaries_pass_faithfulness_after_one_regeneration():
    records = asyncio.run(run_cases.main(Namespace(model="offline", limit=60, verbose=False)))
    assert len(records) == 60
    assert sum(not r["final_problems"] for r in records) / 60 >= 0.98
    assert all(not r["pii_problems"] and r["tool_calls"] <= 8 for r in records)
    assert any(r["regenerated"] for r in records)


def test_faster_review_lets_the_block_threshold_rise(capsys):
    policy_with_model.main()
    lines = capsys.readouterr().out.splitlines()
    alone = next(l for l in lines if l.startswith("analyst alone"))
    assisted = next(l for l in lines if l.startswith("with case summary"))
    block = lambda l: float(l.split("block>=")[1].split()[0])
    assert block(assisted) >= block(alone)


def test_ignoring_the_label_delay_makes_recent_data_look_cleaner(capsys):
    label_delay.main()
    out = capsys.readouterr().out
    as_of = next(l for l in out.splitlines() if "labels as of" in l)
    eventual = next(l for l in out.splitlines() if "eventual labels" in l)
    assert float(as_of.split()[-4].rstrip("%")) < float(eventual.split()[-4].rstrip("%"))
