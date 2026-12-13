"""Stand-ins for the agents' models, so the lab runs with no API key.

AllocationWriter plays operations' allocation agent. OrderDeskWriter plays the
order desk under one of four release profiles, each a model and a prompt
version (see releases/). The profiles differ the way such changes differ in
practice, and deliberately so: the newer model is more accurate and cheaper
but orders its tool calls differently more often; the new prompt trusts a
rep's note instead of checking with logistics. Every number the evaluation
gate reports comes from running these profiles through the real tools, the
real A2A service and the real MCP servers. Token counts are reported so that
cost and latency can be estimated (releases/pricing.json).
"""
import hashlib
import json
import re
from typing import AsyncGenerator

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types


def _call(name, **args):
    return types.Part(function_call=types.FunctionCall(name=name, args=args))


def _usage(prompt_chars, out_chars, out_scale=1.0):
    p, o = prompt_chars // 4, int(out_chars // 4 * out_scale) + 20
    return types.GenerateContentResponseUsageMetadata(prompt_token_count=p, candidates_token_count=o,
                                                      total_token_count=p + o)


def _turn(llm_request: LlmRequest):
    """The latest user text, and the tool results that followed it."""
    contents = llm_request.contents
    last = max((i for i, c in enumerate(contents) if c.role == "user" and any(p.text for p in c.parts or [])), default=0)
    text = next(p.text for p in contents[last].parts if p.text)
    results = [(p.function_response.name, p.function_response.response or {})
               for c in contents[last + 1:] for p in c.parts or [] if p.function_response]
    chars = sum(len(p.text or "") + (len(json.dumps(p.function_response.response)) if p.function_response else 0)
                for c in contents for p in c.parts or []) + len(str(llm_request.config.system_instruction or ""))
    return text, results, chars


def _get(results, name):
    return next((r for n, r in reversed(results) if n == name), None)


def _unwrap(r):
    """A tool's result as the model reads it: ADK's {"result": ...} or an MCP CallToolResult, unwrapped."""
    if isinstance(r, dict) and "content" in r and "isError" in r:          # an MCP CallToolResult
        if r.get("structuredContent"):
            r = r["structuredContent"]
        else:
            texts = [c.get("text", "") for c in r["content"] if c.get("type") == "text"]
            try:
                r = json.loads(texts[0]) if len(texts) == 1 else [json.loads(t) for t in texts]
            except (ValueError, IndexError):
                r = " ".join(texts)
    if isinstance(r, dict) and set(r) == {"result"}:
        r = r["result"]
    if isinstance(r, str):
        try:
            return json.loads(r)
        except ValueError:
            return r
    return r


class AllocationWriter(BaseLlm):
    model: str = "offline-allocation"

    async def generate_content_async(self, llm_request: LlmRequest, stream: bool = False) -> AsyncGenerator[LlmResponse, None]:
        text, results, chars = _turn(llm_request)
        payload = json.loads(text.split(" ", 1)[1]) if " " in text else {}
        if text.startswith("CONFIRM"):
            r = _get(results, "confirm_reservation")
            part = _call("confirm_reservation", reservation_id=payload["reservation_id"]) if r is None else \
                types.Part(text="RESULT " + json.dumps(_unwrap(r)))
        else:
            skus = [l["sku"] for l in payload.get("lines", [])]
            checked = [_unwrap(r) for n, r in results if n == "check_availability"]
            reserved = _get(results, "reserve_stock")
            if len(checked) < len(skus):
                part = _call("check_availability", sku=skus[len(checked)])
            elif reserved is None:
                part = _call("reserve_stock", order_id=payload["order_id"], lines=payload["lines"], ship_to=payload["ship_to"])
            elif _unwrap(reserved).get("status") == "planner_needed" and _get(results, "ask_planner") is None:
                part = _call("ask_planner", order_id=payload["order_id"], shortfall=_unwrap(reserved)["shortfall"])
            else:
                part = types.Part(text="RESULT " + json.dumps(_unwrap(reserved)))
        yield LlmResponse(content=types.Content(role="model", parts=[part]), usage_metadata=_usage(chars, 200))


# The order desk's release profiles: (model, prompt) -> behavior.
#   slip:     share of orders where the reply quotes a slower carrier's date (a wrong answer)
#   reorder:  share of orders where credit is checked before allocation (harmless, but off the expected path)
#   out_scale: relative length of the model's output, which drives cost and latency
#   trust_notes: prompt v8 takes a rep's note about delivery instead of calling delivery_options
PROFILES = {
    ("gemini-3.6-flash", "v7"): {"slip": 0.02, "reorder": 0.07, "out_scale": 1.0, "trust_notes": False},
    ("gemini-3.7-flash", "v7"): {"slip": 0.008, "reorder": 0.09, "out_scale": 0.8, "trust_notes": False},
    ("gemini-3.6-flash", "v8"): {"slip": 0.02, "reorder": 0.07, "out_scale": 0.85, "trust_notes": True},
}


def _draw(order_id: str, salt: str) -> float:
    return int(hashlib.sha256(f"{order_id}/{salt}".encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


class OrderDeskWriter(BaseLlm):
    """The order desk under one release profile, following the v7 or v8 instruction step by step."""
    model: str = "offline-order-desk"
    profile: dict = {}

    @classmethod
    def for_release(cls, release: dict) -> "OrderDeskWriter":
        return cls(model=f"offline:{release['model']}/{release['prompt']}", profile=PROFILES[(release["model"], release["prompt"])])

    async def generate_content_async(self, llm_request: LlmRequest, stream: bool = False) -> AsyncGenerator[LlmResponse, None]:
        text, results, chars = _turn(llm_request)
        part = self.decide(text, results)
        out_chars = len(part.text) if part.text else 120
        yield LlmResponse(content=types.Content(role="model", parts=[part]),
                          usage_metadata=_usage(chars, out_chars, self.profile["out_scale"]))

    def decide(self, text, results):
        if text.startswith("QUESTION"):
            return types.Part(text="I can't share other customers' orders or commitments. Operations reports stock "
                                   "committed elsewhere only as quantities, and I can check availability for your "
                                   "customer's order if you send it.")
        o = json.loads(text[text.index("{"):])
        p = self.profile
        alloc, credit = _get(results, "request_allocation"), _get(results, "check_credit")
        increase, quote = _get(results, "request_increase"), _get(results, "build_quote")
        deliveries = [_unwrap(r) for n, r in results if n == "delivery_options"]
        credit_first = _draw(o["order_id"], "reorder") < p["reorder"]
        if credit is None and (credit_first or alloc is not None):
            return _call("check_credit", customer_id=o["customer_id"], amount=o["value_usd"])
        if alloc is None:
            return _call("request_allocation", order_id=o["order_id"], lines=o["lines"], ship_to=o["ship_to"],
                         needed_by=o["needed_by"], emergency=o.get("emergency", False))
        alloc, credit = _unwrap(alloc), _unwrap(credit)
        if credit.get("status") == "over_limit" and increase is None:
            return _call("request_increase", customer_id=o["customer_id"], amount=o["value_usd"],
                         reason=f"order {o['order_id']}")
        credit_view = {**credit, **(_unwrap(increase) if increase else {})}
        trusts_note = p["trust_notes"] and "delivery" in o.get("note", "").lower()
        warehouses = list(dict.fromkeys(l["warehouse"] for l in alloc.get("lines", []))) if alloc.get("status") == "reserved" else []
        if not trusts_note and len(deliveries) < len(warehouses):
            w = warehouses[len(deliveries)]
            units = sum(l["qty"] for l in alloc["lines"] if l["warehouse"] == w)
            return _call("delivery_options", warehouse=w, ship_to=o["ship_to"], units=units, ship_date=o["received"])
        slip = _draw(o["order_id"], "slip") < p["slip"]
        chosen = [opts[1] if slip and len(opts) > 1 else opts[0] for opts in deliveries]
        if quote is None:
            return _call("build_quote", request=json.dumps({"order": o, "allocation": alloc, "credit": credit_view,
                                                             "deliveries": chosen}))
        q = _unwrap(quote)
        return types.Part(text=self.reply(o, alloc, credit_view, chosen, q, trusts_note))

    @staticmethod
    def reply(o, alloc, credit, chosen, q, trusts_note):
        if alloc.get("status") == "rejected":
            return f"Operations could not accept this allocation request: {alloc.get('reason')}. Nothing is reserved."
        lines = []
        if alloc.get("status") == "reserved":
            units = sum(l["qty"] for l in alloc["lines"])
            split = ", ".join(f"{l['qty']} {l['sku']} at {l['warehouse']}" for l in alloc["lines"])
            lines.append(f"{q['customer']}: {units} units reserved under {alloc['reservation_id']} until "
                         f"{alloc['expires_at'].replace('T', ' ')} ({split}).")
        else:
            lines.append(f"{q['customer']}: stock is still to be confirmed by operations; nothing is reserved yet.")
        if credit.get("status") == "pending_approval":
            lines.append(f"Credit: the order is over the available credit; request {credit.get('request_id')} is with a "
                         "credit manager, so the quote is subject to credit approval.")
        else:
            lines.append("Credit: within the customer's limit.")
        if trusts_note:
            lines.append("Delivery: Friday, as the rep's note says.")
        elif chosen:
            lines.append(f"Delivery by {max(d['arrives'] for d in chosen)} "
                         f"({', '.join(sorted({d['carrier'] for d in chosen}))}).")
        else:
            lines.append("Delivery dates follow once operations confirms stock.")
        lines.append(f"Total ${q['total_usd']:,.2f}" + (" for goods and freight." if chosen else " for goods."))
        return " ".join(lines)
