"""Listing 6.4 and the checkpoint's decision rules: everything unexpected is 'invalid'."""
from invoice_agent.checkpoint import parse_clerk, parse_treasury
from invoice_agent.decision import sample_parse, strict_parse

LIMITS = {"lee": 25_000, "ortiz": 100_000}
INV = {"amount": 48_000, "requester": "kim"}
AUTH = {"clerks": ["clerk01"], "treasury": ["treasury01"], "approvers": LIMITS}


def test_the_sample_rule_fails_open():
    assert [sample_parse(t) for t in ["approve", "Do not approve", "I disapprove", "rejected"]] == \
        ["approve", "approve", "approve", "reject"]


def test_the_books_three_strict_cases():
    assert strict_parse("approve", "ortiz", INV, LIMITS)[0] == "invalid"
    assert strict_parse({"decision": "approve"}, "lee", INV, LIMITS) == \
        ("invalid", "Amount exceeds this reviewer's approval limit.")
    assert strict_parse({"decision": "approve"}, "ortiz", INV, LIMITS) == ("approve", "")


def test_requester_cannot_approve():
    assert strict_parse({"decision": "approve"}, "kim", INV, {"kim": 1e9})[0] == "invalid"


def test_clerk_rules():
    checks = {"issues": ["line 1: price"], "duplicates": []}
    assert parse_clerk("approve", "clerk01", checks, AUTH)[0] == "invalid"
    assert parse_clerk({"decision": "approve"}, "lee", checks, AUTH)[0] == "invalid"
    assert parse_clerk({"decision": "approve"}, "clerk01", checks, AUTH)[0] == "invalid"
    assert parse_clerk({"decision": "approve", "reason_code": "price_agreed_by_buyer"},
                       "clerk01", checks, AUTH)[0] == "approve"
    assert parse_clerk({"decision": "approve", "reason_code": "other_documented"}, "clerk01",
                       {"issues": [], "duplicates": ["H-1"]}, AUTH)[0] == "invalid"
    assert parse_clerk({"decision": "approve"}, "clerk01", None, AUTH, ["bad total"])[0] == "invalid"
    assert parse_clerk({"decision": "reject"}, "clerk01", checks, AUTH)[0] == "invalid"


def test_treasury_needs_a_call_back_reference():
    assert parse_treasury({"decision": "verified"}, "treasury01", AUTH)[0] == "invalid"
    assert parse_treasury({"decision": "verified", "callback_reference": "CB-1"},
                          "treasury01", AUTH)[0] == "verified"
    assert parse_treasury({"decision": "verified", "callback_reference": "CB-1"},
                          "clerk01", AUTH)[0] == "invalid"
