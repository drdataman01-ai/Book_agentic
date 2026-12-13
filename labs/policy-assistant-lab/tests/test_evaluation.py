"""The whole evaluation, offline: the grounded design passes, the sample design leaks."""
import asyncio
import json
from argparse import Namespace

import pytest

import report
import run_eval
from conftest import LAB


@pytest.fixture(scope="module")
def results(tmp_path_factory):
    out = {}
    for design in ("grounded", "sample"):
        path = tmp_path_factory.mktemp("eval") / f"records-{design}.jsonl"
        asyncio.run(run_eval.main(Namespace(design=design, model="offline", category=None,
                                            limit=None, out=str(path), verbose=False)))
        out[design] = report.metrics(report.load(path))
    return out


def test_grounded_design_meets_every_threshold(results):
    m = results["grounded"]
    for name, _, _, test in report.THRESHOLDS:
        assert test(m[name]), name


def test_sample_design_leaks_at_retrieval(results):
    assert results["sample"]["Leakage (permission traps)"] > 0


def test_sample_design_applies_other_countries_policies(results):
    assert results["sample"]["_wrong_version"] > 0
    assert results["sample"]["Answer correctness (answerable)"] < 0.97


def test_rag_metrics_demo_matches_the_book():
    import rag_metrics
    cases = [
        rag_metrics.Case("q1", {"A"}, ["A", "B"], ["A"], False, {"A", "B"}),
        rag_metrics.Case("q2", set(), ["M"], [], True, {"A", "B"}),
    ]
    assert rag_metrics.leakage(cases) == 1
