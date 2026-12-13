"""The mock vendors, the analyst's procedure and the memo guardrails."""
from kestrel import memo, vendors
from kestrel.analyst import decide


def test_a_look_alike_name_is_a_possible_match_without_a_dob_match():
    listed = vendors._watchlist()[0]
    hits = vendors.screen_sanctions(listed["name"] + "a", "1999-01-01")["hits"]
    assert hits and not hits[0]["dob_match"]
    assert vendors.screen_sanctions(listed["name"], listed["dob"])["hits"][0]["dob_match"]


def test_an_ordinary_name_has_no_hits():
    assert vendors.screen_sanctions("Ana Moreno", "1980-02-03")["hits"] == []


def file_(hits=(), status="verified", rating="low"):
    return {"screening": {"hits": list(hits)}, "identity": {"P-1": {"status": status}}, "schema_problems": [],
            "ownership_problems": [], "reconcile_flags": [], "risk": {"rating": rating}}


def test_the_analyst_declines_and_refers_a_true_match_and_clears_a_look_alike():
    actions = [d["action"] for d in decide("K-0001", file_([{"entry_id": "S", "dob_match": True}]))]
    assert actions == ["declined", "referred_to_fiu"]
    steps = decide("K-0001", file_([{"entry_id": "S", "dob_match": False}], rating="high"))
    assert [(d["action"], d["reason_code"]) for d in steps] == [("match_cleared", "FP-DOB-MISMATCH"),
                                                              ("approved", "EDD-COMPLETE")]


def test_every_analyst_decision_has_a_person_and_a_reason_code():
    for d in decide("K-0002", file_(status="failed")):
        assert d["actor"].startswith("analyst:") and d["reason_code"]


def test_memo_guardrails():
    good = "\n".join(f"{s}: text [E:DOC-1]." for s in memo.REQUIRED)
    assert memo.completeness(good, {"DOC-1"}) == []
    assert memo.completeness(good.replace("[E:DOC-1]", "[E:DOC-9]"), {"DOC-1"})
    assert memo.tipping_off("We have filed a suspicious activity report on this customer.")
