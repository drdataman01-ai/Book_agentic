"""The on-call engineer, simulated for the replay (step 5 of Table 7.3).

In production a person reads the brief and clicks approve or reject. In the
replay, the engineer approves a Tier 2 proposal when it is the action the
postmortem says helped, and rejects it otherwise. Only this step can issue
the approval the action server accepts.
"""
from parcelpoint.actions import approval_id


def decide(incident_id: str, proposal: dict, postmortem: dict) -> tuple[bool, str | None]:
    helps = postmortem.get("helps")
    ok = bool(helps) and [proposal["action"], proposal["service"]] == helps
    return ok, approval_id(incident_id, proposal["action"], proposal["service"],
                           proposal.get("target")) if ok else None
