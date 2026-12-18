"""Lab step 2: the scoring server, and the card-history server's data minimization."""
import re

import card_history_server as cards
import scoring_server as scoring
from northgate import store


def explained_txn():
    return int(store.decisions()["explained_txn_id"][-1])


def test_explain_score_returns_what_was_recorded():
    txn = explained_txn()
    r = scoring.explain_score(txn)
    assert r["ok"] and r["model_version"] == store.model_card()["model_version"]
    assert abs(r["score"] - store.decisions()["score_of"][txn]) < 1e-4
    attr = store.attributions(txn)
    assert [f["factor"] for f in r["top_factors"]] == sorted(attr, key=lambda f: -abs(attr[f]))[:5]


def test_no_recorded_score_means_no_explanation():
    assert scoring.explain_score(1)["ok"] is False


def test_similar_cases_are_past_confirmed_cases():
    r = scoring.similar_cases(explained_txn(), 20)
    assert r["ok"] and len(r["cases"]) == 10
    assert all(c["date"] < "2026-06-01" for c in r["cases"])
    sims = [c["similarity"] for c in r["cases"]]
    assert sims == sorted(sims, reverse=True)


def test_there_is_no_scoring_tool():
    assert not hasattr(scoring, "score")


def test_card_history_is_masked_and_bounded():
    r = cards.recent_txns(explained_txn(), 100)
    assert re.fullmatch(r"\*\*\*\* \d{4}", r["card"]) and len(r["transactions"]) <= 30
    assert not re.search(r"\d{12,}", str(r))
