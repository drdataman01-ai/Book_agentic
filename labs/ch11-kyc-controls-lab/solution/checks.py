"""Steps 3, 4, 6 and 7 of Table 11.3: controls written as code.

Each function is a rule with a name and a version; the audit trail records
both. Routing reads only typed fields and check results, never free text.
"""
from pydantic import ValidationError

from .schema import Extraction

SCHEMA_GUARDRAIL = "schema_guardrail@1.2"
RECONCILE_RULE = "reconcile_rule@2"
OWNERSHIP_RULE = "ownership_rule@3"
RISK_RULE = "risk_rule@v7"
ROUTING_RULE = "routing_rule@v4"
CASH_INTENSIVE = {"722511", "453310", "812111", "713120", "522390"}


def schema_check(raw: dict) -> tuple[Extraction | None, list[str]]:
    """Step 3: the extraction must validate against the schema, or the file goes to an analyst."""
    try:
        return Extraction.model_validate(raw), []
    except ValidationError as e:
        return None, [f"{'.'.join(str(x) for x in err['loc'])}: {err['msg']}" for err in e.errors()]


def _key(name: str) -> str:
    return " ".join(name.lower().split())


def reconcile(ex: Extraction, q: dict) -> list[str]:
    """Step 4a: every extracted value must agree with what the applicant declared."""
    flags = []
    if _key(ex.legal_name) != _key(q["legal_name"]):
        flags.append(f"legal name differs: documents '{ex.legal_name}', questionnaire '{q['legal_name']}'")
    if ex.ein != q["ein"]:
        flags.append("EIN differs between documents and questionnaire")
    declared = {_key(o["name"]): o for o in q["owners"]}
    for o in ex.owners:
        d = declared.get(_key(o.name))
        if d is None:
            flags.append(f"owner {o.name} ({o.ownership_pct}%) is in the documents but not declared")
        elif d["pct"] != o.ownership_pct or d["dob"] != o.dob or d["control"] != o.control_person:
            flags.append(f"owner {o.name}: declared details differ from the ownership register")
    for name in declared.keys() - {_key(o.name) for o in ex.owners}:
        flags.append(f"declared owner {name} is not in the ownership register")
    return flags


def ownership_complete(ex: Extraction, q: dict) -> list[str]:
    """Step 4b: beneficial ownership must be complete: every 25% owner identified, a control person named."""
    problems = []
    total = sum(o["pct"] for o in q["owners"])
    if 100 - total >= 25:
        problems.append(f"declared ownership adds up to {total}%: an owner of {100 - total}% may be missing")
    if not any(o["control"] for o in q["owners"]) or not any(o.control_person for o in ex.owners):
        problems.append("no control person is named")
    ids = {_key(d.name) for d in ex.id_documents}
    for o in ex.owners:
        if o.ownership_pct >= 25 and _key(o.name) not in ids:
            problems.append(f"no identity document for {o.name}, who owns {o.ownership_pct}%")
    return problems


def risk_rating(q: dict, formation_date: str, submitted: str, screening_hits: int) -> tuple[str, list[str]]:
    """Step 6: the bank's validated risk-rating methodology, version 7 (simplified, synthetic)."""
    factors = []
    if q["naics"] in CASH_INTENSIVE:
        factors.append(f"cash-intensive NAICS {q['naics']}")
    if q["expected_monthly_volume_usd"] >= 250_000:
        factors.append("expected volume of $250,000 a month or more")
    months = (int(submitted[:4]) - int(formation_date[:4])) * 12 + int(submitted[5:7]) - int(formation_date[5:7])
    if months < 6:
        factors.append("business formed less than six months ago")
    if len(q["owners"]) >= 3:
        factors.append("three or more owners")
    if screening_hits:
        factors.append("possible sanctions match")
    rating = "high" if len(factors) >= 3 or screening_hits else "medium" if factors else "low"
    return rating, factors


def route(schema_problems, flags, ownership, identity_ok, hits, rating) -> tuple[str, list[str]]:
    """Step 7: open by rule only if every check is clean; otherwise an analyst decides."""
    reasons = []
    if schema_problems:
        reasons.append("extraction failed the schema check")
    if flags:
        reasons.append("documents and questionnaire disagree")
    if ownership:
        reasons.append("beneficial ownership incomplete")
    if not identity_ok:
        reasons.append("identity not verified for everyone")
    if hits:
        reasons.append("possible sanctions match")
    if rating != "low":
        reasons.append(f"risk rating {rating}")
    return ("open_by_rule" if not reasons else "analyst"), reasons
