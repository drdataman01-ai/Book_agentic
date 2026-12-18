"""Lab step 2: the controls, on hand-made cases and on the synthetic ERP."""
import pytest

from invoice_agent.controls import (bank_details_changed, find_duplicates, normalize_number,
                                    run_controls, three_way_match)
from offline_models import read_invoice

PO = {"po_id": "PO-1", "supplier_id": "S0001", "lines": [
    {"line": 1, "item": "Rice", "qty": 10, "unit_price": 20.00},
    {"line": 2, "item": "Flour", "qty": 5, "unit_price": 30.00}]}
RECEIPTS = [{"line": 1, "qty": 10}, {"line": 2, "qty": 4}]


def invoice(lines, supplier="S0001", number="RIC-10001", total=0.0, po_id="PO-1"):
    return {"supplier_id": supplier, "invoice_number": number, "po_id": po_id, "total": total,
            "lines": [{"line": n, "qty": q, "unit_price": p} for n, q, p in lines]}


def test_a_clean_match_has_no_issues():
    m = three_way_match(invoice([(1, 10, 20.00), (2, 4, 30.00)]), PO, RECEIPTS)
    assert m["issues"] == [] and not m["qty_over"] and not m["receipt_missing"]


def test_price_within_tolerance_is_accepted():
    assert three_way_match(invoice([(1, 10, 20.15)]), PO, RECEIPTS)["issues"] == []


def test_price_above_tolerance_is_an_issue_and_measured():
    m = three_way_match(invoice([(1, 10, 21.60)]), PO, RECEIPTS)
    assert m["issues"][0].startswith("line 1:") and m["price_variance_max"] == pytest.approx(0.08)


def test_billing_more_than_received():
    m = three_way_match(invoice([(2, 5, 30.00)]), PO, RECEIPTS)
    assert m["qty_over"] and m["issues"][0].startswith("line 2:")


def test_no_receipt_and_no_po():
    assert three_way_match(invoice([(1, 10, 20.0)]), PO, [])["receipt_missing"]
    assert three_way_match(invoice([(1, 10, 20.0)]), None, [])["po_found"] is False


def test_po_from_another_supplier_and_unknown_line():
    m = three_way_match(invoice([(3, 1, 5.0)], supplier="S0002"), PO, RECEIPTS)
    assert len(m["issues"]) == 2


@pytest.mark.parametrize("variant", ["GRE-12345", "gre 12345", "INV GRE12345", "GRE-12345A", "GRE12345"])
def test_invoice_numbers_normalize_alike(variant):
    assert normalize_number(variant) == "GRE12345"


def test_duplicates_by_number_or_by_total_and_po():
    paid = [{"invoice_id": "H-1", "invoice_number": "RIC 10001", "total": 99.0, "po_id": "PO-9"},
            {"invoice_id": "H-2", "invoice_number": "RIC-55555", "total": 320.0, "po_id": "PO-1"},
            {"invoice_id": "H-3", "invoice_number": "RIC-77777", "total": 320.0, "po_id": "PO-2"}]
    assert find_duplicates(invoice([], total=320.0), paid) == ["H-1", "H-2"]


def test_bank_change_window():
    supplier = {"bank_history": [{"changed_on": "2026-09-01"}]}
    assert bank_details_changed(supplier, "2026-11-15")            # 75 days before
    assert not bank_details_changed(supplier, "2026-12-15")        # 105 days before
    assert not bank_details_changed(supplier, "2026-08-30")        # after the invoice date


def test_every_seeded_duplicate_is_caught(month, truth):
    dups = [m for m in month if truth[m["message_id"]]["problem"] == "duplicate"]
    assert dups
    for m in dups:
        assert run_controls(read_invoice(m["document"]))["duplicates"], m["message_id"]


def test_every_recent_bank_change_is_flagged(month, truth):
    changed = [m for m in month if truth[m["message_id"]]["bank_change"] != "none"][:60]
    for m in changed:
        assert run_controls(read_invoice(m["document"]))["bank_details_changed"], m["message_id"]
