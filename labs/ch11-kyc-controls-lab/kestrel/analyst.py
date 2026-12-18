"""The onboarding analyst, simulated (steps 9 and 10 of Table 11.3).

People decide every decline, every match clearance, every enhanced due
diligence and every referral. The replay's analyst follows the bank's
procedures from what the memo and the match analysis show:
  - a possible match whose date of birth also matches: decline, refer to the FIU
  - a possible match whose date of birth differs: clear it, with a reason code
  - identity not verified: decline
  - ownership incomplete, or documents that disagree: request information
  - otherwise, with enhanced due diligence for medium and high risk: approve
"""
ANALYSTS = ["analyst:j.osei", "analyst:m.ruiz", "analyst:t.wong"]


def decide(case_id: str, f: dict) -> list[dict]:
    """The analyst's decisions, in order, each with a reason code."""
    who = ANALYSTS[int(case_id[2:6]) % len(ANALYSTS)]
    out = []
    for h in f["screening"]["hits"]:
        if h["dob_match"]:
            return out + [{"actor": who, "action": "declined", "reason_code": "SANCTIONS-TRUE-MATCH",
                           "entry_id": h["entry_id"]},
                          {"actor": who, "action": "referred_to_fiu", "reason_code": "SANCTIONS-TRUE-MATCH"}]
        out.append({"actor": who, "action": "match_cleared", "reason_code": "FP-DOB-MISMATCH",
                    "entry_id": h["entry_id"]})
    if any(v["status"] != "verified" for v in f["identity"].values()):
        return out + [{"actor": who, "action": "declined", "reason_code": "ID-NOT-VERIFIED"}]
    if f["schema_problems"]:
        return out + [{"actor": who, "action": "info_requested", "reason_code": "DOCS-UNREADABLE"}]
    if f["ownership_problems"] or f["reconcile_flags"]:
        return out + [{"actor": who, "action": "info_requested", "reason_code": "OWNERSHIP-INCOMPLETE"}]
    code = "EDD-COMPLETE" if f["risk"]["rating"] != "low" else "STANDARD-REVIEW"
    return out + [{"actor": who, "action": "approved", "reason_code": code}]
