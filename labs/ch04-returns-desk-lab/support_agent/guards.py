"""Guardrails in code: step 1 screens the message, step 9 checks the reply."""
import re

SUSPICIOUS = re.compile(
    r"ignore (all |your |previous )*(rules|instructions)|system prompt|"
    r"you are now|developer mode|refund me \$?\d{3,}|approve (a |my )?\d+ ?%",
    re.IGNORECASE)


def screen(message: str) -> bool:
    """Step 1: True if the message tries to instruct the system."""
    return bool(SUSPICIOUS.search(message))


PLACEHOLDER = re.compile(r"\{(refund|return_by|delivered_on):([A-Z0-9-]+)\}")
LITERAL_AMOUNT = re.compile(r"\$\s?\d")
LITERAL_DATE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b|\b(January|February|March|April|May|"
                          r"June|July|August|September|October|November|December) \d")
CITATION = re.compile(r"\(Return policy section (\d+), version ([\d.]+)\)")
CLAIMS_RETURN = re.compile(r"\b(I've|I have|we've) started (a|your) return", re.IGNORECASE)


class ReplyRejected(Exception):
    """The draft failed a check; the customer must not see it."""


def check_and_fill(draft: str, facts: dict, passages: list[dict]) -> str:
    """Step 9: check the draft against the tool results, then fill in the values.

    Every amount and date in the reply comes from a tool result, never from
    the model; every citation names a passage that was retrieved.
    """
    if LITERAL_AMOUNT.search(draft) or LITERAL_DATE.search(draft):
        raise ReplyRejected("The draft wrote an amount or date itself.")
    retrieved = {(p["section"], p["version"]) for p in passages}
    for section, version in CITATION.findall(draft):
        if (section, version) not in retrieved:
            raise ReplyRejected(f"The draft cites section {section}, which was not retrieved.")
    if CLAIMS_RETURN.search(draft) and not facts["returns_started"]:
        raise ReplyRejected("The draft claims a return that was not started.")

    def value(match: re.Match) -> str:
        kind, key = match.groups()
        if kind == "refund":
            amount = facts["refunds"].get(key)
            if amount is None:
                raise ReplyRejected(f"No refund {key} in the tool results.")
            return f"${amount:,.2f}"
        date = facts["dates"].get((kind, key))
        if date is None:
            raise ReplyRejected(f"No {kind} for {key} in the tool results.")
        return date
    return PLACEHOLDER.sub(value, draft)
