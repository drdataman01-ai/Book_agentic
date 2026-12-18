"""The agents' tools. Each agent is given only its own (Table 9.3).

Every tool takes the case from the session, where the signed-in app put it
(state "case_id"); no model ever names a booking. Every tool that changes
the case checks that the calling agent owns it.
"""
import functools
from datetime import datetime

from google.adk.tools import ToolContext

from coral.case import SeatHold

from coral import clock
from coral.reservations import get_reservations
from coral.store import get_store

from .rules import compensation, is_special, vouchers_allowed


def _ctx(tool_context: ToolContext):
    case_id = tool_context.state.get("case_id")
    if not case_id:
        raise PermissionError("No verified booking in this session.")
    store = get_store()
    case, _ = store.get(case_id)
    return store, case, store.booking(case.booking_ref)


def _guard(fn):
    """Turn a refused handoff or a missing permission into an error the agent can read."""
    @functools.wraps(fn)
    def wrapper(*args, **kwargs):
        try:
            return fn(*args, **kwargs)
        except (PermissionError, ValueError, KeyError) as e:
            return {"ok": False, "error": type(e).__name__, "message": str(e)}
    return wrapper


def _log(store, case, kind, **body):
    store.log(case.case_id, clock.now().isoformat(timespec="seconds"), kind, **body)


# ---- shared ---------------------------------------------------------------------------
@_guard
def get_case(tool_context: ToolContext) -> dict:
    """The disruption case: stage, needs, hold, itinerary, compensation and handoff history."""
    store, case, booking = _ctx(tool_context)
    return {"ok": True, "now": clock.now().strftime("%Y-%m-%dT%H:%M"), "case": case.model_dump(mode="json"),
            "booking": {k: booking[k] for k in ("destination", "origin", "cabin")} |
                       {"travellers": len(booking["passengers"])}}


@_guard
def hand_to_person(reason: str, tool_context: ToolContext) -> dict:
    """Hand the case to a person in the contact centre, with a one-line reason."""
    store, case, _ = _ctx(tool_context)
    store.hand_off(case.case_id, tool_context.agent_name, "human", "contact_centre", reason)
    _log(store, case, "to_person", by=tool_context.agent_name, reason=reason)
    return {"ok": True, "message": "A colleague in our contact centre will take over and has the whole case."}


# ---- intake ---------------------------------------------------------------------------
@_guard
def record_needs(needs: list[str], note: str, tool_context: ToolContext) -> dict:
    """Record what the passenger needs (e.g. "must arrive by Friday 18:00", "wheelchair").
    Any special-assistance need hands the case to a person at once, by rule."""
    store, case, _ = _ctx(tool_context)
    store.update(case.case_id, tool_context.agent_name, needs=case.needs + needs)
    _log(store, case, "needs", needs=needs, note=note)
    if is_special(case.needs + needs):
        store.hand_off(case.case_id, tool_context.agent_name, "human", "contact_centre",
                       f"special assistance: {', '.join(needs)}")
        _log(store, case, "to_person", by="rule", reason="special assistance")
        return {"ok": True, "handed_to_person": True,
                "message": "Special assistance needed: a colleague will contact the passenger now."}
    return {"ok": True, "handed_to_person": False}


@_guard
def route_to_rebooking(note: str, tool_context: ToolContext) -> dict:
    """Hand the case to the rebooking agent, with the passenger's constraints in one line."""
    store, case, _ = _ctx(tool_context)
    if is_special(case.needs):
        return {"ok": False, "error": "SPECIAL_NEEDS", "message": "Cases with special needs go to a person."}
    store.hand_off(case.case_id, tool_context.agent_name, "rebooking", "rebooking_agent", note)
    return {"ok": True}


# ---- rebooking ------------------------------------------------------------------------
@_guard
def find_options(tool_context: ToolContext, after: str = "", arrive_by: str = "",
                 airports: list[str] | None = None) -> dict:
    """Search replacement flights to the booking's destination for all its travellers.
    after / arrive_by: YYYY-MM-DDTHH:MM (optional). airports: e.g. ["LIS", "OPO"]."""
    store, case, b = _ctx(tool_context)
    return get_reservations().options(b["destination"], len(b["passengers"]), b["cabin"],
                                      after or None, arrive_by or None, airports or ["LIS"])


@_guard
def hold_seats(flight: str, tool_context: ToolContext) -> dict:
    """Hold seats on one flight for ten minutes. Describe it as held until the time given,
    never as booked. Call release_hold first to hold a different flight."""
    store, case, b = _ctx(tool_context)
    if case.owner != tool_context.agent_name:
        raise PermissionError("not the owner")
    r = get_reservations().hold_seats(case.case_id, flight, b["cabin"], len(b["passengers"]))
    if r.get("ok"):
        store.update(case.case_id, tool_context.agent_name, hold=SeatHold(
            flight=r["flight"], cabin=r["cabin"], hold_id=r["hold_id"],
            expires_at=datetime.fromisoformat(r["held_until"])))
    return r


@_guard
def release_hold(tool_context: ToolContext) -> dict:
    """Release this case's seat hold, for example when the passenger wants another flight."""
    store, case, _ = _ctx(tool_context)
    store.update(case.case_id, tool_context.agent_name, hold=None)
    return get_reservations().release_hold(case.case_id)


@_guard
def reissue(hold_id: str, tool_context: ToolContext) -> dict:
    """Reissue the ticket on a held flight. Works only after the passenger has pressed
    Confirm in the app for exactly this hold, and only while the hold is live."""
    store, case, b = _ctx(tool_context)
    if case.owner != tool_context.agent_name:
        raise PermissionError("not the owner")
    if tool_context.state.get("confirmed_hold") != hold_id:
        return {"ok": False, "error": "NOT_CONFIRMED", "message": "The passenger has not confirmed this hold."}
    r = get_reservations().reissue(case.case_id, hold_id)
    if r.get("ok"):
        store.update(case.case_id, tool_context.agent_name, hold=None, new_itinerary=r["itinerary"])
        _log(store, case, "itinerary", flight=r["itinerary"][0], dep=r["dep"], arr=r["arr"])
    return r


@_guard
def hand_to_care(note: str, tool_context: ToolContext) -> dict:
    """Hand the case to the care agent once the new itinerary is confirmed.
    Compensation is computed now, by rule, from the case facts."""
    store, case, b = _ctx(tool_context)
    original = get_reservations().flights[case.original_flight]
    new = get_reservations().flights[case.new_itinerary[0]] if case.new_itinerary else None
    if new:
        store.update(case.case_id, tool_context.agent_name,
                     compensation_eur=compensation(original, new["arr"]) * len(b["passengers"]))
    store.hand_off(case.case_id, tool_context.agent_name, "care", "care_agent", note)
    return {"ok": True}


# ---- care -----------------------------------------------------------------------------
@_guard
def get_entitlements(tool_context: ToolContext) -> dict:
    """What the passenger is entitled to: the compensation computed by rule (do not change
    it), the reason, and which vouchers the rules allow."""
    store, case, b = _ctx(tool_context)
    original = get_reservations().flights[case.original_flight]
    new = get_reservations().flights[case.new_itinerary[0]]
    issued = [e["voucher"] for e in store.events(case.case_id) if e["kind"] == "voucher"]
    return {"ok": True, "compensation_eur": case.compensation_eur, "cause": case.cause,
            "extraordinary_circumstances": case.cause in ("weather", "atc"),
            "travellers": len(b["passengers"]),
            "vouchers_allowed": [v for v in vouchers_allowed(original, new["dep"]) if v not in issued],
            "vouchers_issued": issued, "claim_how": "In the app, under Trips > Claims, within 2 years."}


@_guard
def issue_voucher(kind: str, tool_context: ToolContext) -> dict:
    """Issue a meal or hotel voucher, if the rules allow it and it was not issued already."""
    store, case, b = _ctx(tool_context)
    if case.owner != tool_context.agent_name:
        raise PermissionError("not the owner")
    original = get_reservations().flights[case.original_flight]
    new = get_reservations().flights[case.new_itinerary[0]]
    issued = [e["voucher"] for e in store.events(case.case_id) if e["kind"] == "voucher"]
    if kind not in vouchers_allowed(original, new["dep"]) or kind in issued:
        return {"ok": False, "error": "NOT_ALLOWED", "message": f"No {kind} voucher under the rules."}
    _log(store, case, "voucher", voucher=kind, travellers=len(b["passengers"]))
    return {"ok": True, "voucher": kind, "travellers": len(b["passengers"])}


@_guard
def close_case(note: str, tool_context: ToolContext) -> dict:
    """Close the case once the passenger has their itinerary and has been told their entitlements."""
    store, case, _ = _ctx(tool_context)
    store.hand_off(case.case_id, tool_context.agent_name, "closed", "nobody", note)
    return {"ok": True}
