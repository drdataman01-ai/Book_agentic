"""Steps 3, 4, 6 and 7 of Table 10.2: controls written as code.

Each function is a rule with a name and a version; the audit trail records
both. Routing reads only typed fields and check results, never free text.

Lab step 2: reconcile, ownership_complete and route are skeletons. Write
them, or run `python use_solution.py` to copy in solution/checks.py.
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
    # SKELETON (Lab step 2). Return one flag per disagreement between the extraction and the
    # questionnaire: legal name (compare with _key), EIN, any owner in the documents who was not
    # declared, any declared owner missing from the register, and any owner whose percentage,
    # date of birth or control flag differs. An empty list means they agree.
    raise NotImplementedError("Lab step 2: write reconcile (see solution/checks.py)")


def ownership_complete(ex: Extraction, q: dict) -> list[str]:
    """Step 4b: beneficial ownership must be complete: every 25% owner identified, a control person named."""
    # SKELETON (Lab step 2). Return one problem for each of: declared ownership short of 100% by
    # 25 points or more (an owner of 25% may be missing); no control person in the questionnaire
    # or in the register; an owner of 25% or more with no identity document in the extraction.
    raise NotImplementedError("Lab step 2: write ownership_complete (see solution/checks.py)")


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
    # SKELETON (Lab step 2). Return ("open_by_rule", []) only when there are no schema problems, no
    # reconciliation flags, no ownership problems, identity is verified, there are no screening
    # hits and the rating is low. Otherwise return ("analyst", reasons), one reason per failed check.
    # Read only these typed inputs: never any text from a document or a model.
    raise NotImplementedError("Lab step 2: write route (see solution/checks.py)")