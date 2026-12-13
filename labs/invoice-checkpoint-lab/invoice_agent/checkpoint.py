"""What each reviewer may decide, and who may decide it (Section 6.5).

Every function here fails closed: anything that is not a well-formed
decision from the review form, made by a person allowed to make it,
returns "invalid", which keeps the workflow paused. Identity always comes
from the verified session (the review interface passes it as
temp:reviewer), never from the decision payload.
"""
from .decision import strict_parse

CLERK_DECISIONS = {"approve", "reject", "request_info", "correct"}
REASON_CODES = {"price_agreed_by_buyer", "receipt_now_posted", "duplicate_confirmed_not",
                "supplier_credit_note", "other_documented"}


def form(node_input):
    """Only a dict from the review form counts. Free text never does."""
    return node_input if isinstance(node_input, dict) else None


def parse_clerk(node_input, reviewer, checks, authority, validation=None) -> tuple[str, str]:
    d = form(node_input)
    if d is None:
        return "invalid", "Decision must come from the review form, not free text."
    if reviewer not in authority.get("clerks", []):
        return "invalid", "Only an AP clerk may resolve an exception."
    decision = d.get("decision")
    if decision not in CLERK_DECISIONS:
        return "invalid", f"Unknown decision {decision!r}."
    if decision == "approve" and (validation or checks is None):
        return "invalid", "The invoice failed validation: correct the fields, which re-runs the controls."
    if decision == "approve" and (checks or {}).get("issues") and d.get("reason_code") not in REASON_CODES:
        return "invalid", "Approving an invoice with a failed control needs a reason code."
    if decision == "approve" and (checks or {}).get("duplicates"):
        return "invalid", "A suspected duplicate cannot be approved; reject it or correct the data."
    if decision == "reject" and not d.get("reason"):
        return "invalid", "A rejection needs a reason for the supplier."
    if decision == "correct" and not isinstance(d.get("fields"), dict):
        return "invalid", "A correction must give the corrected fields."
    return decision, ""


def parse_approval(node_input, reviewer, invoice, requester, authority) -> tuple[str, str]:
    """Budget-holder approval: the book's strict_parse, with the requester from the ERP."""
    if reviewer is None:
        return "invalid", "No verified reviewer on this request."
    return strict_parse(node_input, reviewer,
                        {"amount": invoice["total"], "requester": requester},
                        authority.get("approvers", {}))


def parse_treasury(node_input, reviewer, authority) -> tuple[str, str]:
    d = form(node_input)
    if d is None:
        return "invalid", "Decision must come from the review form, not free text."
    if reviewer not in authority.get("treasury", []):
        return "invalid", "Only treasury may verify bank-detail changes."
    if d.get("decision") not in {"verified", "rejected"}:
        return "invalid", f"Unknown decision {d.get('decision')!r}."
    if d["decision"] == "verified" and not d.get("callback_reference"):
        return "invalid", "Verification needs the reference of the call-back to the supplier."
    return d["decision"], ""
