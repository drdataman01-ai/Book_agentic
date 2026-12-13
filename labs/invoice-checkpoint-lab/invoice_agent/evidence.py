"""Check an evidence pack against the documents it cites (Table 6.7, sixth row).

A finding is supported when every line it cites exists, and what it says
failed is one of the controls that actually failed. The explanation agent
may summarize; it may not add a failure that the controls did not find.
"""
import re

from meridian.erp import get_erp


def _cite_exists(cite: str, invoice: dict, checks: dict) -> bool:
    erp = get_erp()
    if m := re.fullmatch(r"invoice line (\d+)", cite):
        return any(l["line"] == int(m[1]) for l in invoice["lines"])
    if m := re.fullmatch(r"PO line (\d+)", cite):
        po = erp.get_po(invoice["po_id"]) or {"lines": []}
        return any(l["line"] == int(m[1]) for l in po["lines"])
    if m := re.fullmatch(r"receipt line (\d+)", cite):
        return any(r["line"] == int(m[1]) for r in erp.get_receipts(invoice["po_id"]))
    if m := re.fullmatch(r"paid invoice (\S+)", cite):
        return m[1] in (checks or {}).get("duplicates", [])
    return cite in {"invoice totals", "risk score", "purchase order"}


def _claim_matches(text: str, checks: dict, validation: list) -> bool:
    t = text.lower()
    known = [i.lower() for i in (checks or {}).get("issues", [])]
    known += [f"validation: {v}".lower() for v in validation or []]
    if (checks or {}).get("duplicates"):
        known.append("possible duplicate of an invoice already paid")
    if (checks or {}).get("risk") is not None:
        known.append("risk score")
    return any(k in t for k in known)


def check_evidence(pack: dict, invoice: dict, checks: dict, validation: list) -> list[dict]:
    return [{**f, "supported": bool(f["cited_lines"]) and
             all(_cite_exists(c, invoice, checks) for c in f["cited_lines"]) and
             _claim_matches(f["what_failed"], checks, validation)} for f in pack["findings"]]
