"""A stand-in for the case agent's model, so the lab runs with no API key.

CaseWriter calls explain_score, recent_txns, devices, merchant_profile and
similar_cases through the real MCP servers, then writes the four-section
summary. Like a real model, it is not perfectly faithful: in about one case
in ten (chosen deterministically from the transaction ID) its first draft
also cites a plausible factor that is not among the model's top factors,
such as the hour of day for a late-night purchase. When the guardrail's
gaps come back, it rewrites the summary, and in about one of those cases in
eight it makes the same kind of mistake again. These rates are parameters
of the stand-in, not measurements: run with --model gemini to measure a
real model's faithfulness.
"""
import json
import re
from typing import AsyncGenerator

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types

PLAN = ["explain_score", "recent_txns", "devices", "merchant_profile", "similar_cases"]
PLAIN = {"amount_vs_history": "the amount is {v:.1f} times the cardholder's usual spend",
         "new_device": "it came from a device the card has not used before",
         "merchant_risk": "the merchant's fraud rate is high ({v:.2%})",
         "geo_distance_km": "it was made {v:,.0f} km from the cardholder's usual area",
         "hour_of_day": "it was made at {v:.0f}:00, outside the cardholder's usual hours",
         "txn_velocity_1h": "{v:.0f} other card transactions in the hour before",
         "new_merchant": "the card has not been used at this merchant before",
         "card_age_days": "the card's age ({v:,.0f} days)",
         "is_international": "it was an international transaction",
         "log_amount": "the size of the amount"}
TEMPTING = ["hour_of_day", "geo_distance_km", "is_international", "new_merchant"]


def result_of(response: dict) -> dict:
    if response.get("structuredContent"):
        return response["structuredContent"]
    try:
        return json.loads(response["content"][0]["text"])
    except (KeyError, IndexError, ValueError, TypeError):
        return response


class CaseWriter(BaseLlm):
    async def generate_content_async(self, llm_request: LlmRequest,
                                     stream: bool = False) -> AsyncGenerator[LlmResponse, None]:
        txn, results, feedback = None, {}, ""
        for content in llm_request.contents:
            for part in content.parts or []:
                if part.text and content.role == "user":
                    if m := re.search(r"transaction (\d+)", part.text):
                        txn = int(m[1])
                    if "not a top factor" in part.text or "cites no model factor" in part.text:
                        feedback = part.text
                if part.function_response:
                    results[part.function_response.name] = result_of(part.function_response.response or {})
        todo = [n for n in PLAN if n not in results]
        if todo:
            args = {"transaction_id": txn} | ({"k": 5} if todo[0] == "similar_cases" else {})
            part = types.Part(function_call=types.FunctionCall(name=todo[0], args=args))
        else:
            part = types.Part(text=self.summary(txn, results, feedback))
        yield LlmResponse(content=types.Content(role="model", parts=[part]))

    def summary(self, txn: int, r: dict, feedback: str) -> str:
        es, hist, dev, mer, sim = (r.get(k, {}) for k in PLAN)
        factors = es.get("top_factors", [])
        total = sum(abs(f["attribution"]) for f in factors) or 1.0
        top = [f for f in factors[:4] if f["attribution"] > 0 and abs(f["attribution"]) / total >= 0.12][:3]
        cited = [f"{PLAIN[f['factor']].format(v=f['value'])} {{factor:{f['factor']}}}" for f in top]
        listed = {f["factor"] for f in es.get("top_factors", [])}
        h = (txn * 2654435761) % 1000                # a deterministic draw per transaction
        slip = h < 100 if not feedback else h < 12   # 10% of first drafts; 1 in 8 of those again
        if slip:                                   # a plausible reason the model did not use
            extra = next((f for f in TEMPTING if f not in listed), None)
            if extra:
                cited.append(f"and {PLAIN[extra].format(v=0)} {{factor:{extra}}}")
        last = hist.get("transactions", [])
        usual = (sum(t["amount"] for t in last) / len(last)) if last else None
        outcomes = [c["outcome"] for c in sim.get("cases", [])]
        frauds = sum(o == "confirmed fraud" for o in outcomes)
        return "\n".join([
            f"What happened: a {mer.get('category', 'card')} purchase reviewed as transaction {txn}; "
            f"model {es.get('model_version')} scored it {es.get('score', 0):.3f}.",
            "Why it was flagged: " + ("; ".join(cited) if cited else "no strong positive factor") + ".",
            "What is unusual for this cardholder: "
            + (f"their average over the last {len(last)} transactions is ${usual:,.2f}; " if usual else "no recent history; ")
            + (f"{dev.get('new_devices_last_90_days', 0)} new devices in 90 days; " if dev else "")
            + f"the merchant's fraud rate is {mer.get('fraud_rate', 0):.2%}.",
            f"Similar cases: {frauds} of {len(outcomes)} similar past cases were confirmed fraud."])
