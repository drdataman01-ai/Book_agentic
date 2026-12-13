"""Steps 1 and 2 of Table 9.3: the engine's proposal, and accepting it with no agent involved."""
from . import clock
from .case import DisruptionCase
from .reservations import Reservations
from .store import CaseStore


def create_cases(store: CaseStore, bookings: dict, flights: dict) -> None:
    """When a flight is cancelled, a case is created for each booking on it."""
    for ref, b in bookings.items():
        f = flights[b["flight"]]
        store.create(DisruptionCase(case_id=f"CASE-{ref}", booking_ref=ref, passengers=b["passengers"],
                                    original_flight=b["flight"], cause=f["cause"]))


def proposal(res: Reservations, booking: dict) -> dict | None:
    """The re-accommodation engine: the earliest same-route flight with seats now."""
    r = res.options(booking["destination"], len(booking["passengers"]), booking["cabin"])
    return r["options"][0] if r.get("ok") and r["options"] else None


def accept(store: CaseStore, res: Reservations, booking: dict, flight: str) -> dict:
    """The passenger pressed Accept: hold and reissue in code, then close the case."""
    case_id = f"CASE-{booking['booking_ref']}"
    hold = res.hold_seats(case_id, flight, booking["cabin"], len(booking["passengers"]))
    if not hold.get("ok"):
        return hold
    r = res.reissue(case_id, hold["hold_id"])
    if not r.get("ok"):
        res.release_hold(case_id)
        return r
    from coral_desk.rules import compensation
    case, v = store.get(case_id)
    store.save(case.model_copy(update={
        "stage": "closed", "owner": "nobody", "new_itinerary": r["itinerary"],
        "compensation_eur": compensation(res.flights[case.original_flight], r["arr"]) * len(case.passengers),
        "history": case.history + ["passenger accepted the engine's proposal in the app"]}), v)
    store.log(case_id, clock.now().isoformat(timespec="seconds"), "itinerary", flight=flight,
              dep=r["dep"], arr=r["arr"], via="accept")
    return r
