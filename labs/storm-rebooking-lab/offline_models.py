"""Stand-ins for the three agents' model, so the storm replay runs with no API key.

Each stand-in follows its agent's instruction with simple rules, through the
real tools, the real case store and the real reservation system. They are
honest about the system's limits -- a busy reservation system, a hold that
expires, a flight that does not fit -- because those come from the systems,
not from the stand-ins. Run the replay with --model gemini to use the pinned
Gemini model for all three agents.
"""
import json
import re
from datetime import datetime, timedelta
from typing import AsyncGenerator

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types

SPECIAL = re.compile(r"wheelchair|infant|baby|unaccompanied|minor|medical|assistance", re.I)
USAGE = types.GenerateContentResponseUsageMetadata(prompt_token_count=0, candidates_token_count=0,
                                                   total_token_count=0)


def _call(name, **args):
    return types.Part(function_call=types.FunctionCall(name=name, args=args))


def _text(t):
    return types.Part(text=t)


class _StandIn(BaseLlm):
    def turn(self, llm_request: LlmRequest):
        """The passenger's latest message, and this agent's tool results since then."""
        contents = llm_request.contents
        last = max((i for i, c in enumerate(contents) if c.role == "user" and any(
            p.text and not p.text.startswith("For context") for p in c.parts or [])), default=0)
        message = next(p.text for p in contents[last].parts if p.text)
        results, all_results = [], []
        for i, c in enumerate(contents):
            for p in c.parts or []:
                if p.function_response:
                    item = (p.function_response.name, p.function_response.response or {})
                    all_results.append(item)
                    if i > last:
                        results.append(item)
        said = [p.text for c in contents[last + 1:] if c.role == "model" for p in c.parts or [] if p.text]
        return message, results, all_results, said

    async def generate_content_async(self, llm_request: LlmRequest,
                                     stream: bool = False) -> AsyncGenerator[LlmResponse, None]:
        part = self.decide(*self.turn(llm_request))
        yield LlmResponse(content=types.Content(role="model", parts=[part]), usage_metadata=USAGE)

    @staticmethod
    def get(results, name):
        return next((r for n, r in reversed(results) if n == name), None)


class Intake(_StandIn):
    def decide(self, message, results, all_results, said):
        if not self.get(results, "get_case"):
            return _call("get_case")
        if self.get(results, "route_to_rebooking") or self.get(results, "hand_to_person"):
            return _text("Thank you, I've passed your request on.")
        if r := self.get(results, "record_needs"):
            if r.get("handed_to_person"):
                return _text("Thank you. Because you need assistance, a colleague will look after you personally.")
            return _call("route_to_rebooking", note=self.note)
        if re.search(r"\b(person|someone|human|agent)\b", message, re.I):
            return _call("hand_to_person", reason="passenger asked to talk to a person")
        needs = []
        if m := SPECIAL.search(message):
            needs.append(message.split(". ")[-1].strip(". ") if "need" in message else m.group(0))
        if m := re.search(r"by (\d{4}-\d\d-\d\dT\d\d:\d\d)", message):
            needs.append(f"must arrive by {m[1]}")
        if "Porto" in message:
            needs.append("can fly from Porto")
        if "tomorrow morning" in message:
            needs.append("prefers tomorrow morning")
        if "earliest" in message:
            needs.append("earliest possible")
        self.note = "; ".join(needs) or "wants a new flight"
        return _call("record_needs", needs=needs or ["new flight"], note=self.note)

    note: str = ""


class Rebooking(_StandIn):
    def decide(self, message, results, all_results, said):
        case_r = self.get(results, "get_case")
        if not case_r:
            return _call("get_case")
        if self.get(results, "hand_to_care"):
            r = self.get(results, "reissue")
            return _text(f"You're booked on {r['itinerary'][0]}, departing {r['dep'][5:].replace('T', ' ')}.")
        if self.get(results, "hand_to_person"):
            return _text("A colleague in our contact centre will take it from here.")
        case, now = case_r["case"], case_r["now"]
        if SPECIAL.search(message):
            return _call("hand_to_person", reason="special assistance mentioned during rebooking")
        busy = sum(1 for n, r in all_results if r.get("error") == "BUSY")
        if busy >= 3:
            return _call("hand_to_person", reason="holds cannot be placed: reservation system busy")
        last = results[-1] if results else None
        if last and last[1].get("error") == "BUSY":
            return _text(f"Our reservation system is very busy. I'll try again in {last[1]['retry_in_s']} seconds.")
        hold = case.get("hold")
        if (r := self.get(results, "reissue")) and r.get("ok"):
            return _call("hand_to_care", note=f"rebooked on {r['itinerary'][0]}")
        if hold and re.search(r"\bconfirm\b", message, re.I) and not re.search(r"doesn't|not|too", message):
            if hold["expires_at"][:16] <= now:          # never reissue an expired hold
                if not self.get(results, "release_hold"):
                    return _call("release_hold")
            elif not self.get(results, "reissue"):
                return _call("reissue", hold_id=hold["hold_id"])
            else:
                return _call("hand_to_person", reason=f"reissue failed: {self.get(results, 'reissue').get('error')}")
        if hold and not self.get(results, "release_hold") and not self.get(results, "hold_seats"):
            if re.search(r"doesn't work|too late|something else|another", message, re.I):
                self.after[case["case_id"]] = hold_dep(all_results)
                return _call("release_hold")
            return _text(f"Your seats are still held until {hold['expires_at'][11:16]}. Press Confirm to book them.")
        if h := self.get(results, "hold_seats"):
            if h.get("ok"):
                return _text(f"I've held {h['seats']} seat(s) on {h['flight']} from {h['from']}, departing "
                             f"{h['dep'][5:].replace('T', ' ')} and arriving {h['arr'][5:].replace('T', ' ')}. "
                             f"They are held until {h['held_until'][11:]} -- press Confirm in the app to book them.")
            if h.get("error") != "BUSY":
                return _call("find_options", **self.search(case, message))
        if o := self.get(results, "find_options"):
            if o.get("ok") and o["options"]:
                return _call("hold_seats", flight=o["options"][0]["flight"])
            if o.get("ok"):
                return _call("hand_to_person", reason="no flight meets the passenger's constraint")
        return _call("find_options", **self.search(case, message))

    after: dict = {}

    def search(self, case, message):
        args, needs = {}, " ".join(case["needs"])
        if m := re.search(r"must arrive by (\S+)", needs + " " + message):
            args["arrive_by"] = m[1]
        if "Porto" in needs + message:
            args["airports"] = ["LIS", "OPO"]
        if "tomorrow morning" in needs:
            args["after"] = "2026-02-15T06:00"
        if a := self.after.get(case["case_id"]):
            args["after"] = max(args.get("after", ""), a)
        return args


def hold_dep(all_results):
    h = next((r for n, r in reversed(all_results) if n == "hold_seats" and r.get("ok")), None)
    return (datetime.fromisoformat(h["dep"]) + timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M") if h else ""


class Care(_StandIn):
    def decide(self, message, results, all_results, said):
        earlier = [n for n, _ in all_results[:len(all_results) - len(results)]]
        if "get_entitlements" in earlier and not results:                    # the passenger's answer to the explanation
            if re.search(r"disagree|speak to someone|person", message, re.I):
                return _call("hand_to_person", reason="passenger disputes the compensation")
            return _call("close_case", note="itinerary confirmed, entitlements explained")
        if self.get(results, "close_case"):
            return _text("Your case is closed. Have a safe journey.")
        if self.get(results, "hand_to_person"):
            return _text("A colleague will call you about your compensation.")
        e = self.get(results, "get_entitlements")
        if not e:
            return _call("get_entitlements")
        issued = [r["voucher"] for n, r in results if n == "issue_voucher" and r.get("ok")]
        todo = [v for v in e["vouchers_allowed"] if v not in issued]
        if todo:
            return _call("issue_voucher", kind=todo[0])
        vouchers = f"I've issued {' and '.join(issued)} vouchers in the app. " if issued else ""
        if e["compensation_eur"]:
            comp = (f"Under EU261 you are owed €{e['compensation_eur']} in compensation for this cancellation "
                    f"({e['travellers']} traveller(s)).")
        elif e["extraordinary_circumstances"]:
            comp = ("The cancellation was caused by the storm, an extraordinary circumstance, so EU261 "
                    "compensation is not owed; you are still entitled to care and to this rebooking.")
        else:
            comp = "Because you were rebooked close to your original time, no compensation is owed."
        return _text(f"{vouchers}{comp} To claim: {e['claim_how']} Is there anything else I can help with?")


def offline_models() -> dict:
    return {"intake": Intake(model="intake"), "rebooking": Rebooking(model="rebooking"),
            "care": Care(model="care")}
