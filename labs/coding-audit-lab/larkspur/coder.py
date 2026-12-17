"""A simulated certified coder, working from Larkspur's written review procedure.

For each stay the coder reviews the agent's lines and records one action per
line: accept, resequence (right code, wrong role), or reject with a reason.
Then the coder adds any code the chart supports that is missing, citing the
passage relied on. A stay the agent could not code is coded from the chart.

The coder is simulated from the answer key, so the lab shows whether the
tables and controls hold, not how well people code. One human failure is
built in, because audits exist to find it: in some of the stays where the
agent coded sepsis that the physician later ruled out (chosen by a hash of
the encounter ID), the coder, working fast, accepts the agent's lines as
they stand.
"""
import hashlib
from datetime import datetime, timedelta

from .grouper import group
from .hashing import codes_string, sha256

CODING_DAY = datetime(2026, 11, 16, 7, 0)
CODERS = [f"CODER-{n:02d}" for n in range(1, 7)]
MINUTES_FROM_SCRATCH = 28.0      # Larkspur's measured average for an inpatient chart (lab assumption)
MINUTES_TO_REVIEW = 9.0          # reading a chart with suggestions and evidence links
MINUTES_PER_CHANGE = 2.0         # each reject, resequence or add


def _h(eid: str) -> int:
    return int(hashlib.sha256(eid.encode()).hexdigest(), 16)


def review_stay(eid: str, lines: list[dict], exception: str | None, key: dict) -> tuple[list[dict], float]:
    """Actions for one stay, and the coder's minutes. `lines` carry code, role, status, failures, line_no."""
    gold = key["at_coding"]
    principal, secondary, ev = gold["principal"], set(gold["secondary"]), gold["evidence"]
    actions = []
    if exception:
        for code in [principal] + gold["secondary"]:
            actions.append({"line_no": None, "code": code, "role": "principal" if code == principal else "secondary",
                            "action": "add", "reason_code": "CODED_FROM_CHART", "evidence_passage_id": ev.get(code)})
        return actions, MINUTES_FROM_SCRATCH
    rubber = ("ruled_out" in key["traps"] and any(l["code"] == "A41.9" and l["role"] == "principal"
                                                   and l["status"] == "passed" for l in lines) and _h(eid + "review") % 3 == 0)
    kept, blocked = set(), set()
    for l in lines:
        a = {"line_no": l["line_no"], "code": l["code"], "role": l["role"], "evidence_passage_id": None}
        if l["status"] == "blocked":
            a.update(action="reject", reason_code=(l["failures"] or "BLOCKED").split(",")[0], role=None)
            blocked.add(l["code"])
        elif rubber:
            a.update(action="accept", reason_code=None)
            kept.add(l["code"])
        elif l["code"] == principal or l["code"] in secondary:
            right = "principal" if l["code"] == principal else "secondary"
            if l["role"] == right:
                a.update(action="accept", reason_code=None)
            else:
                a.update(action="resequence", reason_code="SEQUENCING", role=right)
            kept.add(l["code"])
        else:
            reason = ("RULED_OUT" if l["code"] == "A41.9" else
                      "CLINICAL_INDICATORS_ONLY" if l["code"] in ("J96.01", "E87.1") else "NOT_SUPPORTED")
            a.update(action="reject", reason_code=reason, role=None)
        actions.append(a)
    for code in [principal] + gold["secondary"]:
        if code in kept:
            continue
        if rubber and code == principal:
            continue                                   # the stamped principal stands
        reason = ("BLOCKED_LINE_VALID" if code in blocked else
                  "CORRECTED_CODE" if code == "N18.30" and "N18.3" in blocked else "MISSED")
        actions.append({"line_no": None, "code": code, "role": "secondary" if rubber or code != principal else "principal",
                        "action": "add", "reason_code": reason, "evidence_passage_id": ev.get(code)})
    changes = sum(a["action"] != "accept" for a in actions)
    return actions, MINUTES_TO_REVIEW + MINUTES_PER_CHANGE * changes


def review_run(run_id: str, batch: dict, stays: dict, lines: dict, exceptions: dict, key: dict):
    """Coder actions and billing releases for a production run."""
    actions, releases, minutes = [], [], {}
    clock = CODING_DAY
    for eid in sorted(stays):
        if not stays[eid]["ready"]:
            continue                                   # held until the discharge summary is signed
        exc = exceptions.get(eid)
        acts, mins = review_stay(eid, lines.get(eid, []), exc, key[eid])
        minutes[eid] = mins
        coder = CODERS[_h(eid) % len(CODERS)]
        for n, a in enumerate(acts, 1):
            actions.append({"action_id": f"A-{run_id[-6:]}-{eid}-{n:02d}", "run_id": run_id, "encounter_id": eid,
                            "coder_ref": coder, "acted_at": clock + timedelta(minutes=mins * n / len(acts)), **a})
        final = [a for a in acts if a["action"] in ("accept", "resequence", "add")]
        principal = next(a["code"] for a in final if a["role"] == "principal")
        secondaries = [a["code"] for a in final if a["role"] == "secondary"]
        g = group(principal, secondaries)
        codes = codes_string(principal, secondaries)
        clock += timedelta(minutes=mins / len(CODERS))
        releases.append({"release_id": f"BR-{eid}", "run_id": run_id, "encounter_id": eid, "principal": principal,
                         "codes": codes, "codes_sha256": sha256(codes), "group_id": g["group_id"], "tier": g["tier"],
                         "weight": g["weight"], "released_at": clock, "released_by": "him_release@1.0"})
    return actions, releases, minutes
