"""The deterministic accounts-payable controls (step 4 of Table 6.3).

LAB STEP 2: complete three_way_match, normalize_number, find_duplicates and
bank_details_changed, then run
    python -m pytest tests/test_controls.py -q
The completed version is in solution/controls.py (`python use_solution.py`).
"""
import re
from datetime import date, timedelta

from meridian.erp import ERP, get_erp

from .risk import features, score

PRICE_TOLERANCE = 0.01          # 1% above the purchase-order price is accepted
BANK_CHANGE_DAYS = 90           # a bank-detail change this recent goes to treasury


def three_way_match(invoice: dict, po: dict | None, receipts: list[dict]) -> dict:
    """Compare the invoice with its purchase order and goods receipts, line by line.

    Return a dict with:
      po_found            False if po is None (then stop: nothing else can be checked)
      receipt_missing     True if no goods receipt has been posted
      qty_over            True if any line invoices more than was received
      price_variance_max  the largest (invoice unit price / PO unit price - 1)
      issues              one human-readable string per failed check, e.g.
                          "line 2: unit price 19.80 is 7.6% above PO price 18.40"
                          (the evidence pack cites these, so start line issues
                          with "line N:")
    A price more than PRICE_TOLERANCE above the PO price is an issue; so is a
    purchase order from another supplier, and an invoice line not on the PO.
    """
    raise NotImplementedError("Lab step 2: complete three_way_match")


def normalize_number(number: str) -> str:
    """'GRE-12345', 'gre 12345', 'INV GRE12345' and 'GRE-12345A' all become 'GRE12345'."""
    raise NotImplementedError("Lab step 2: complete normalize_number")


def find_duplicates(invoice: dict, candidates: list[dict]) -> list[str]:
    """IDs of paid invoices that this invoice duplicates.

    A duplicate has the same normalized invoice number, or the same total
    for the same purchase order.
    """
    raise NotImplementedError("Lab step 2: complete find_duplicates")


def bank_details_changed(supplier: dict, on: str, days: int = BANK_CHANGE_DAYS) -> bool:
    """True if any entry in supplier["bank_history"] has a changed_on date
    (YYYY-MM-DD) within the `days` before the date `on`, inclusive."""
    raise NotImplementedError("Lab step 2: complete bank_details_changed")


def run_controls(invoice: dict, erp: ERP | None = None) -> dict:
    erp = erp or get_erp()
    po = erp.get_po(invoice["po_id"])
    match = three_way_match(invoice, po, erp.get_receipts(invoice["po_id"]))
    candidates = erp.find_similar(invoice["supplier_id"], invoice["total"], invoice["invoice_date"])
    duplicates = find_duplicates(invoice, candidates)
    supplier = erp.supplier(invoice["supplier_id"]) or {}
    checks = {
        **match,
        "duplicates": duplicates,
        "bank_details_changed": bank_details_changed(supplier, invoice["invoice_date"]),
        "requester": po["requester"] if po else None,
        "cost_centre": po["cost_centre"] if po else None,
    }
    checks["clean_match"] = (match["po_found"] and not match["receipt_missing"]
                             and not match["qty_over"] and not duplicates
                             and not any("not on the purchase order" in i or "another supplier" in i
                                         for i in match["issues"]))
    checks["risk"] = score(features(invoice, checks, erp.supplier_stats(invoice["supplier_id"]),
                                    supplier))
    return checks
