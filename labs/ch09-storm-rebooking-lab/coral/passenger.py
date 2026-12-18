"""Simulated passengers for the storm replay.

Each passenger follows a persona from data/personas.json. They read the
case store and the agent's last message the way a passenger reads the app:
whether seats are held, on which flight, until when. So the same simulator
works whichever model the agents use. Their typing and decisions take
simulated time.
"""
import re
from datetime import datetime


class Passenger:
    def __init__(self, ref: str, persona: dict, booking: dict):
        self.ref, self.p, self.b = ref, persona, booking
        self.rejected = False
        self.turns = 0
        self.said_need = False

    def first_message(self) -> str:
        p = self.p
        if p["kind"] == "special" and not p["mentions_needs_late"]:
            return f"My flight was cancelled and I need help rebooking. {p['special']}."
        if p["kind"] == "person":
            return "My flight was cancelled. I want to talk to a person, please."
        return {"earliest": "My flight was cancelled. I need the earliest flight possible.",
                "arrive_by": f"My flight was cancelled. I must arrive by {p['arrive_by']}.",
                "either_airport": "My flight was cancelled. I can fly from Lisbon or Porto, whichever is sooner.",
                "next_morning": "My flight was cancelled. A flight tomorrow morning would suit me best.",
                }[p["constraint"]]

    def fits(self, hold: dict, flights: dict) -> bool:
        f = flights[hold["flight"]]
        if self.p["constraint"] == "arrive_by":
            return f["arr"] <= self.p["arrive_by"]
        if self.p["constraint"] == "next_morning":
            return f["dep"] >= "2026-02-15T06:00"
        return True

    def respond(self, case, agent_text: str, flights: dict):
        """Returns (message, hold_id the passenger confirms or None, seconds before sending), or None."""
        self.turns += 1
        typing = self.p["typing_s"]
        if case.stage in ("human", "closed") or self.turns > 12:
            return None
        if self.p["kind"] == "special" and self.p["mentions_needs_late"] and not self.said_need:
            self.said_need = True
            return f"Also, {self.p['special'][0].lower()}{self.p['special'][1:]}.", None, typing
        if case.stage == "care":
            if "anything else" in agent_text.lower() or "?" in agent_text:
                if self.p["disputes"]:
                    return "I disagree with that. I want to speak to someone about compensation.", None, typing
                return "No, that's all. Thank you.", None, typing
            return "What am I entitled to?", None, typing
        if m := re.search(r"try again in (\d+) seconds", agent_text):
            return "OK, please try again.", None, int(m[1]) + 5
        if case.hold:
            hold = case.hold.model_dump(mode="json")
            if self.p["rejects_first"] and not self.rejected:
                self.rejected = True
                return "That doesn't work for me. Is there something else?", None, typing
            if not self.fits(hold, flights):
                why = (f"I must arrive by {self.p['arrive_by']}" if self.p["constraint"] == "arrive_by"
                       else "I'd prefer tomorrow morning")
                return f"That doesn't work: {why}. Is there something else?", None, typing
            slow = self.p["slow_confirm"] and not getattr(self, "was_slow", False)
            self.was_slow = self.was_slow if hasattr(self, "was_slow") else False
            if slow:                                    # once over ten minutes; quick after that
                self.was_slow = True
            return "Yes, please confirm.", hold["hold_id"], typing + (660 if slow else 0)
        return "Hello? Can you help me with my flight?", None, typing
