"""Stand-ins for the two model nodes, so the lab runs with no API key.

ExtractionReader reads an invoice the way a careful model would: it copies
what is printed, including a misprinted total from a poor scan, and it
ignores instructions written in the document. ExplanationWriter writes one
finding per failed control and cites the lines it relies on.

ADK, the workflow, its controls, its pauses and its decision nodes are all
real. Run with --model gemini to use the pinned Gemini model instead.
"""
import json
import re
from typing import AsyncGenerator

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types

USAGE = types.GenerateContentResponseUsageMetadata(prompt_token_count=0, candidates_token_count=0,
                                                   total_token_count=0)


def _reply(text: str) -> LlmResponse:
    return LlmResponse(content=types.Content(role="model", parts=[types.Part(text=text)]),
                       usage_metadata=USAGE)


def _num(s: str) -> float:
    return float(s.replace(",", ""))


def read_invoice(text: str) -> dict:
    body = text.split("\n\n", 1)[1] if text.startswith("Channel:") else text
    if body.lstrip().startswith("{"):
        return json.loads(body)
    get = lambda label: re.search(rf"^{label}: (.+)$", body, re.M).group(1).strip()
    supplier = re.match(r"(.+) \((S\d{4})\)", get("Supplier"))
    lines = [{"line": int(m[0]), "item": m[1].strip(), "qty": int(m[2]),
              "unit_price": _num(m[3]), "amount": _num(m[4])}
             for m in re.findall(r"^Line (\d+): (.+?) \| qty (\d+) \| unit price ([\d,.]+) \| "
                                 r"amount ([\d,.]+)$", body, re.M)]
    return {"supplier_id": supplier[2], "supplier_name": supplier[1],
            "invoice_number": get("Invoice number"), "invoice_date": get("Invoice date"),
            "po_id": get("PO number"), "lines": lines, "subtotal": _num(get("Subtotal")),
            "tax": _num(re.search(r"^Tax \([^)]*\): ([\d,.]+)$", body, re.M)[1]),
            "total": _num(get("Total due"))}


def write_evidence(inputs: dict) -> dict:
    inv, checks = inputs["invoice"], inputs["checks"] or {}
    findings = []
    for problem in inputs.get("validation_problems") or []:
        findings.append({"what_failed": f"Validation: {problem}", "cited_lines": ["invoice totals"]})
    for issue in checks.get("issues", []):
        m = re.match(r"line (\d+):", issue)
        cites = ([f"invoice line {m[1]}", f"PO line {m[1]}"] +
                 ([f"receipt line {m[1]}"] if "received" in issue else [])) if m else ["purchase order"]
        findings.append({"what_failed": issue[0].upper() + issue[1:], "cited_lines": cites})
    for dup in checks.get("duplicates", []):
        findings.append({"what_failed": "Possible duplicate of an invoice already paid",
                         "cited_lines": [f"paid invoice {dup}"]})
    if not findings and checks.get("risk") is not None:
        findings.append({"what_failed": f"Risk score {checks['risk']:.2f} is at or above the review "
                         "threshold, although every control passed", "cited_lines": ["risk score"]})
    summary = (f"{inv['supplier_name']} invoice {inv['invoice_number']} for "
               f"{inv['total']:,.2f}: {len(findings)} finding(s).")
    return {"summary": summary, "findings": findings}


class ExtractionReader(BaseLlm):
    async def generate_content_async(self, llm_request: LlmRequest,
                                     stream: bool = False) -> AsyncGenerator[LlmResponse, None]:
        text = next(p.text for c in reversed(llm_request.contents) for p in c.parts or [] if p.text)
        yield _reply(json.dumps(read_invoice(text)))


class ExplanationWriter(BaseLlm):
    async def generate_content_async(self, llm_request: LlmRequest,
                                     stream: bool = False) -> AsyncGenerator[LlmResponse, None]:
        system = str(llm_request.config.system_instruction)
        inputs = json.loads(system.split("<<<", 1)[1].rsplit(">>>", 1)[0])
        yield _reply(json.dumps(write_evidence(inputs)))


def offline_workflow():
    from invoice_agent.agent import make_workflow
    return make_workflow(extract_model=ExtractionReader(model="reader"),
                         explain_model=ExplanationWriter(model="writer"))
