"""The reservation system (owner: Reservation systems), as the reservation server presents it.

Seat inventory is never copied: it is read live here. hold_seats places a hold
that expires after ten minutes and is idempotent per case; reissue accepts only
a live hold. The system has a fixed capacity for searches, holds and reissues
per minute; above it, it answers with a structured BUSY error and a retry time
(back-pressure, Section 9.6), instead of slowing down for everyone.
"""
import json
import threading
from datetime import datetime, timedelta
from pathlib import Path

from . import clock

DATA = Path(__file__).resolve().parents[1] / "data"
HOLD_MINUTES = 10


class Reservations:
    def __init__(self, per_minute: int = 12, halve_at: datetime | None = None):
        self.flights = json.loads((DATA / "flights.json").read_text())
        self.per_minute = per_minute
        self.halve_at = halve_at                    # the chaos test: capacity halves from then on
        self.calls: dict[str, int] = {}             # simulated minute -> calls
        self.holds: dict[str, dict] = {}
        self.tickets: dict[str, list[str]] = {}
        self.attempts: list[dict] = []              # every reissue attempt, for the evaluation
        self.lock = threading.Lock()
        self._n = 0

    # -- capacity ------------------------------------------------------------------------
    def _admit(self) -> dict | None:
        t = clock.now()
        minute = t.strftime("%Y-%m-%dT%H:%M")
        used = self.calls.get(minute, 0)
        limit = self.per_minute // 2 if self.halve_at and t >= self.halve_at else self.per_minute
        if used >= limit:
            return {"ok": False, "error": "BUSY", "retry_in_s": 60 - t.second + 5,
                    "message": "The reservation system is busy. Retry shortly."}
        self.calls[minute] = used + 1
        return None

    def _free(self, flight: str, cabin: str) -> int:
        held = sum(h["n"] for h in self.holds.values()
                   if h["flight"] == flight and h["cabin"] == cabin and h["expires_at"] > clock.now())
        return self.flights[flight]["seats"].get(cabin, 0) - held

    # -- the three tools -----------------------------------------------------------------
    def options(self, destination: str, n: int, cabin: str, after: str | None = None,
                arrive_by: str | None = None, airports: list[str] | None = None, limit: int = 5) -> dict:
        with self.lock:
            if busy := self._admit():
                return busy
            airports = airports or ["LIS"]
            after = after or clock.now().strftime("%Y-%m-%dT%H:%M")
            found = [f for f in self.flights.values()
                     if not f["cancelled"] and f["to"] == destination and f["from"] in airports
                     and f["dep"] >= after and (not arrive_by or f["arr"] <= arrive_by)
                     and self._free(f["flight"], cabin) >= n]
            found.sort(key=lambda f: f["arr"])
            return {"ok": True, "options": [{"flight": f["flight"], "from": f["from"], "to": f["to"],
                                             "dep": f["dep"], "arr": f["arr"], "cabin": cabin,
                                             "seats_free": self._free(f["flight"], cabin)}
                                            for f in found[:limit]]}

    def hold_seats(self, case_id: str, flight: str, cabin: str, n: int) -> dict:
        with self.lock:
            now = clock.now()
            live = next((h for h in self.holds.values() if h["case_id"] == case_id and h["expires_at"] > now), None)
            if live:                                           # idempotent per case
                return {"ok": True, "existing": True, **self._show(live)}
            if busy := self._admit():
                return busy
            if flight not in self.flights or self.flights[flight]["cancelled"]:
                return {"ok": False, "error": "NO_SUCH_FLIGHT"}
            if self._free(flight, cabin) < n:
                return {"ok": False, "error": "NO_SEATS", "message": "Those seats have just gone."}
            self._n += 1
            hold = {"hold_id": f"H{self._n:05d}", "case_id": case_id, "flight": flight, "cabin": cabin,
                    "n": n, "expires_at": now + timedelta(minutes=HOLD_MINUTES)}
            self.holds[hold["hold_id"]] = hold
            return {"ok": True, "existing": False, **self._show(hold)}

    def release_hold(self, case_id: str) -> dict:
        with self.lock:
            gone = [k for k, h in self.holds.items() if h["case_id"] == case_id]
            for k in gone:
                del self.holds[k]
            return {"ok": True, "released": gone}

    def reissue(self, case_id: str, hold_id: str) -> dict:
        with self.lock:
            now = clock.now()
            hold = self.holds.get(hold_id)
            problem = ("MISSING_HOLD" if hold is None or hold["case_id"] != case_id else
                       "EXPIRED_HOLD" if hold["expires_at"] <= now else None)
            self.attempts.append({"case_id": case_id, "hold_id": hold_id, "at": now.isoformat(),
                                  "problem": problem})
            if problem:
                return {"ok": False, "error": problem, "message": "No live hold: place a new hold first."}
            if busy := self._admit():
                self.attempts[-1]["problem"] = "BUSY"
                return busy
            f = self.flights[hold["flight"]]
            f["seats"][hold["cabin"]] -= hold["n"]
            del self.holds[hold_id]
            self.tickets[case_id] = [hold["flight"]]
            return {"ok": True, "itinerary": [hold["flight"]], "dep": f["dep"], "arr": f["arr"],
                    "from": f["from"], "to": f["to"]}

    def _show(self, h: dict) -> dict:
        f = self.flights[h["flight"]]
        return {"hold_id": h["hold_id"], "flight": h["flight"], "cabin": h["cabin"], "seats": h["n"],
                "from": f["from"], "dep": f["dep"], "arr": f["arr"],
                "held_until": h["expires_at"].strftime("%Y-%m-%dT%H:%M")}


_default: Reservations | None = None


def get_reservations() -> Reservations:
    global _default
    if _default is None:
        _default = Reservations()
    return _default


def use_reservations(r: Reservations) -> None:
    global _default
    _default = r
