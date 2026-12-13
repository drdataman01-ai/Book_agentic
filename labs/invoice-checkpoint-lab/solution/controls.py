"""The deterministic accounts-payable controls (step 4 of Table 6.3).

This is the completed version of invoice_agent/controls.py. Copy it over
the skeleton with `python use_solution.py` if you get stuck.
"""
import re
from datetime import date, timedelta

from meridian.erp import ERP, get_erp

from .risk import features, score

PRICE_TOLERANCE = 0.01          # 1% above the purchase-order price is accepted
BANK_CHANGE_DAYS = 90           # a bank-detail change this recent goes to treasury


def three_way_match(invoice: dict, po: dict | None, receipts: list[dict]) -> dict:
    """Compare the invoice with its purchase order and goods receipts, line by line."""
    issues, variance, qty_over = [], 0.0, False
    if po is None:
        return {"po_found": False, "receipt_missing": True, "qty_over": False,
                "price_variance_max": 0.0, "issues": ["purchase order not found"]}
    if po["supplier_id"] != invoice["supplier_id"]:
        issues.append(f"purchase order {po['po_id']} belongs to another supplier")
    if not receipts:
        issues.append("no goods receipt posted yet")
    po_lines = {l["line"]: l for l in po["lines"]}
    received = {r["line"]: r["qty"] for r in receipts}
    for line in invoice["lines"]:
        ordered = po_lines.get(line["line"])
        if ordered is None:
            issues.append(f"invoice line {line['line']} is not on the purchase order")
            continue
        v = line["unit_price"] / ordered["unit_price"] - 1
        variance = max(variance, v)
        if v > PRICE_TOLERANCE:
            issues.append(f"line {line['line']}: unit price {line['unit_price']:.2f} is "
                          f"{v:.1%} above PO price {ordered['unit_price']:.2f}")
        if receipts and line["qty"] > received.get(line["line"], 0):
            qty_over = True
            issues.append(f"line {line['line']}: invoiced qty {line['qty']} exceeds "
                          f"received qty {received.get(line['line'], 0)}")
    return {"po_found": True, "receipt_missing": not receipts, "qty_over": qty_over,
            "price_variance_max": round(variance, 4), "issues": issues}


def normalize_number(number: str) -> str:
    """'GRE-12345', 'gre 12345', 'INV GRE12345' and 'GRE-12345A' all become 'GRE12345'."""
    n = re.sub(r"[^A-Z0-9]", "", number.upper())
    n = n.removeprefix("INV")
    return re.sub(r"(?<=\d)[A-Z]$", "", n)


def find_duplicates(invoice: dict, candidates: list[dict]) -> list[str]:
    """IDs of paid invoices that this invoice duplicates.

    A duplicate has the same normalized invoice number, or the same total
    for the same purchase order.
    """
    mine = normalize_number(invoice["invoice_number"])
    return [c["invoice_id"] for c in candidates
            if normalize_number(c["invoice_number"]) == mine
            or (abs(c["total"] - invoice["total"]) < 0.005 and c["po_id"] == invoice["po_id"])]


def bank_details_changed(supplier: dict, on: str, days: int = BANK_CHANGE_DAYS) -> bool:
    """True if the supplier's bank details changed in the `days` before date `on`."""
    start = (date.fromisoformat(on) - timedelta(days=days)).isoformat()
    return any(start <= h["changed_on"] <= on for h in supplier.get("bank_history", []))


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
