"""The synthetic library, the metadata lint and the local search index."""
import json
from collections import Counter

import pytest

from app.local_index import FilterError, get_index, parse_filter
from conftest import LAB
from validate_manifest import problems

MANIFEST = [json.loads(l) for l in (LAB / "data/manifests/policies.jsonl").read_text().splitlines()]
QUESTIONS = [json.loads(l) for l in (LAB / "eval/questions.jsonl").read_text().splitlines()]


def test_sixty_current_policies_for_three_countries():
    assert len(MANIFEST) == 60
    assert {e["structData"]["country"] for e in MANIFEST} == {"UK", "US", "DE", "GLOBAL"}


def test_every_manifest_entry_validates():
    for e in MANIFEST:
        assert problems(e) == [], e["id"]


def test_lint_blocks_a_german_policy_tagged_global():
    entry = next(e for e in MANIFEST if e["id"].startswith("DE-LEAVE"))
    bad = {**entry, "structData": {**entry["structData"], "country": "GLOBAL"}}
    text = (LAB / "data/library" / entry["content"]["uri"].split("/", 3)[3]).read_text()
    assert problems(bad, text)


def test_lint_blocks_a_manager_document_open_to_all():
    entry = next(e for e in MANIFEST if e["id"].startswith("GLOBAL-DISCIPLINE"))
    bad = {**entry, "structData": {**entry["structData"], "audience": "all"}}
    assert problems(bad)


def test_evaluation_set_matches_table_5_9():
    assert Counter(q["category"] for q in QUESTIONS) == {
        "answerable": 120, "grade": 30, "silent": 30, "permission": 30,
        "freshness": 20, "multihop": 10}


def test_every_key_fact_is_in_a_gold_document():
    text = {}
    for path in (LAB / "data/library").rglob("*.txt"):
        body = path.read_text()
        text[body.splitlines()[1].split()[1].rstrip(".")] = body
    for q in QUESTIONS:
        gold = " ".join(text[d] for d in q["gold_docs"])
        assert all(k in gold for k in q["key_facts"]), q["id"]


@pytest.mark.parametrize("bad", ['country: "UK"', 'country: ANY(UK)', 'colour: ANY("red")',
                                 'country: ANY("UK") OR audience: ANY("all")', ""])
def test_a_filter_that_cannot_be_parsed_is_refused(bad):
    with pytest.raises(FilterError):
        parse_filter(bad)


def test_filtered_results_meet_every_condition():
    index = get_index("grounded")
    f = 'country: ANY("DE", "GLOBAL") AND audience: ANY("all") AND grade_band: ANY("all")'
    for query in ["leave", "travel class", "performance rating", "pension"]:
        for p in index.search(query, filter=f, top_k=10):
            meta = index.meta[p["doc_id"]]
            assert meta["country"] in {"DE", "GLOBAL"} and meta["audience"] == "all"
            assert meta["grade_band"] == "all"


def test_the_sample_index_holds_old_versions_and_cannot_filter():
    sample = get_index("sample")
    assert {"UK-EXPENSES-v5", "UK-EXPENSES-v6"} <= {p["doc_id"] for p in sample.passages}
    with pytest.raises(FilterError):
        sample.search("leave", filter='country: ANY("UK")')
