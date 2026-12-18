"""The lab's payment grouper: a deliberately small stand-in for MS-DRG grouping.

A stay's group is the family of its principal diagnosis; its tier is the
highest severity among its secondary diagnoses (major, minor or none); the
group and tier give a relative weight, and weight times the base rate is
the expected payment. The families, severities and weights are invented
for the lab. They behave like the real thing in one way that matters to
the chapter: adding one severe secondary diagnosis can raise the payment
for a stay by a third or more.
"""
from .codeset import codes

GROUPER_VERSION = "lab-grouper@fy2027"
BASE_RATE = 6500.0
WEIGHTS = {  # family: (none, minor, major)
    "SEPSIS": (1.05, 1.30, 1.85), "PNEUMONIA": (0.90, 1.05, 1.45), "HEART_FAILURE": (0.85, 1.00, 1.35),
    "COPD": (0.75, 0.95, 1.20), "UTI": (0.80, 0.95, 1.30), "AKI": (0.85, 1.00, 1.45),
    "AMI": (1.10, 1.35, 1.80), "RESP_FAILURE": (1.10, 1.30, 1.60),
}
TIERS = ("none", "minor", "major")


def group(principal: str, secondaries: list[str]) -> dict:
    cs = codes()
    family = (cs.get(principal) or {}).get("family") or "UNGROUPABLE"
    level = max((TIERS.index(cs[c]["severity"]) for c in secondaries if c in cs), default=0)
    tier = TIERS[level]
    weight = WEIGHTS[family][level] if family in WEIGHTS else 0.0
    return {"group_id": f"{family}/{tier}", "tier": tier, "weight": weight,
            "payment": round(weight * BASE_RATE, 2)}
