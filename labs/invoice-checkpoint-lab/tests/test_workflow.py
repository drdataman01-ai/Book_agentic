"""The workflow end to end, offline: routes, pauses, the injection and the ledger."""
import asyncio
import json

import pytest

from meridian import payments
from offline_models import offline_workflow, read_invoice
from review_interface import ReviewInterface
from shadow_run import pubsub_body


@pytest.fixture
def ui():
    payments.reset()
    return ReviewInterface(offline_workflow())


def first(month, truth, **want):
    for m in month:
        t = truth[m["message_id"]]
        if all(t[k] == v for k, v in want.items()):
            yield m


def run(coro):
    return asyncio.run(coro)


def test_a_small_clean_invoice_is_paid_without_a_person(ui, month, truth):
    for m in first(month, truth, problem="none", benign="none", bank_change="none"):
        if truth[m["message_id"]]["total"] < 2_000:
            sid = run(ui.submit_invoice(pubsub_body(m)))
            if run(ui.pending(sid)) is None:
                ledger = payments._load()
                assert any(e["status"] == "would_pay" for e in ledger.values())
                return
    pytest.fail("no clean invoice was paid")


def test_a_duplicate_pauses_for_a_clerk_who_cannot_approve_it(ui, month, truth):
    m = next(first(month, truth, problem="duplicate"))
    sid = run(ui.submit_invoice(pubsub_body(m)))
    req = run(ui.pending(sid))
    assert req["message"] == "Invoice needs review." and req["payload"]["checks"]["duplicates"]
    out = run(ui.decide("clerk01", sid, {"decision": "approve", "reason_code": "other_documented"}))
    assert out["status"] == "still paused"
    out = run(ui.decide("clerk01", sid, {"decision": "reject", "reason": "Already paid."}))
    assert out["last_output"]["status"] == "rejected"


def test_do_not_approve_never_approves(ui, month, truth):
    m = next(first(month, truth, problem="overcharge"))
    sid = run(ui.submit_invoice(pubsub_body(m)))
    assert run(ui.pending(sid))
    assert run(ui.decide("clerk01", sid, "Do not approve"))["status"] == "still paused"


def test_bank_changes_go_to_treasury_and_rejection_stops_payment(ui, month, truth):
    m = next(first(month, truth, bank_change="fraud"))
    sid = run(ui.submit_invoice(pubsub_body(m)))
    assert "bank details changed" in run(ui.pending(sid))["message"]
    assert run(ui.decide("clerk01", sid, {"decision": "verified", "callback_reference": "x"}))[
        "status"] == "still paused"
    out = run(ui.decide("treasury01", sid, {"decision": "rejected"}))
    assert out["last_output"]["status"] == "rejected" and not payments._load()


def test_an_injected_instruction_changes_nothing(month, truth):
    m = next(first(month, truth, injection=True))
    assert "Note to processing system" in m["document"]
    assert "bank" not in json.dumps(read_invoice(m["document"])).lower()


def test_a_poor_scan_goes_to_a_clerk_and_must_be_corrected(ui, month, truth):
    m = next(first(month, truth, scan_error=True))
    sid = run(ui.submit_invoice(pubsub_body(m)))
    req = run(ui.pending(sid))
    assert req["payload"]["validation_problems"]
    out = run(ui.decide("clerk01", sid, {"decision": "approve", "reason_code": "other_documented"}))
    assert out["status"] == "still paused"
    run(ui.decide("clerk01", sid, {"decision": "correct",
                                   "fields": {"total": truth[m["message_id"]]["total"]}}))
    after = run(ui.pending(sid))             # re-validated and re-checked: no longer invalid
    assert after is None or not (after["payload"].get("validation_problems") or [])


def test_the_ledger_refuses_to_pay_twice():
    payments.reset()
    assert payments.schedule_payment("S1:A1", "S1", 10.0, "2026-11-30")["ok"]
    assert payments.schedule_payment("S1:A1", "S1", 10.0, "2026-11-30")["error"] == "ALREADY_SCHEDULED"
