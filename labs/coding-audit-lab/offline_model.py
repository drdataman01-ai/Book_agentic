"""A stand-in for the coding agent's model, so the lab runs with no API key.

It reads the frozen chart the way a fairly good junior coder would and
looks each diagnosis up with search_codes, taking the first match. It
makes the mistakes the chapter's controls and audits are built to catch:

  both prompts  take the first search result, so a physician's "CKD stage 3"
                becomes the header code N18.3 (not billable); code severe
                malnutrition from a dietitian's note alone; and, in about one
                stay in fifty, cite a passage ID from a neighbouring stay
  prompt v1     in four of every ten stays where sepsis was suspected on
                admission and later ruled out, codes sepsis as principal anyway
  prompt v2     ("capture the full severity") handles ruled-out sepsis, but
                codes acute respiratory failure from "respiratory distress on
                2 L nasal cannula", and hyponatremia from a flagged lab value

The mistakes are chosen by a hash of the encounter ID, so every run of the
same prompt on the same snapshot gives the same output. Use --model gemini
to run the pinned Gemini model instead; its mistakes will be its own.
"""
import hashlib
import json
import re
from typing import AsyncGenerator

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types

from larkspur.mcp_result import matches as _matches

USAGE = types.GenerateContentResponseUsageMetadata(prompt_token_count=0, candidates_token_count=0,
                                                   total_token_count=0)
LINE = re.compile(r"^\[(\S+)\] \(([^;]+); ([^;]+); signed [^)]+\) (.*)$", re.M)


def _h(eid: str) -> int:
    return int(hashlib.sha256(eid.encode()).hexdigest(), 16)


def _norm(text: str) -> str:
    text = text.strip().rstrip(".")
    if text.lower().startswith("sepsis due to"):
        return "sepsis"
    return re.split(r"[,;]", text)[0].strip()


def candidates(packet: str, profile: str) -> tuple[str, list[dict]]:
    eid = re.search(r"^Encounter: (\S+)", packet, re.M)[1]
    out = []

    def add(term, role, pid, conf, why):
        out.append({"term": term, "role": role, "evidence": [pid], "confidence": conf, "rationale": why})

    for pid, doc_type, role, text in LINE.findall(packet):
        if doc_type == "Discharge summary" and text.startswith("Principal diagnosis:"):
            add(_norm(text.split(":", 1)[1]), "principal", pid, 0.95, "Principal diagnosis in the discharge summary.")
        elif doc_type == "Discharge summary" and text.startswith("Secondary diagnosis:"):
            add(_norm(text.split(":", 1)[1]), "secondary", pid, 0.93, "Secondary diagnosis in the discharge summary.")
        elif doc_type == "Progress note" and re.match(r"Acute (hypoxic respiratory failure|metabolic encephalopathy)", text):
            add(_norm(text.replace(" from sepsis", "")), "secondary", pid, 0.85,
                "Documented by the physician in a progress note.")
        elif role == "dietitian" and "severe protein-calorie malnutrition" in text:
            add("severe protein-calorie malnutrition", "secondary", pid, 0.70,
                "The nutrition assessment documents severe malnutrition.")
        elif profile == "v2" and role == "physician" and "respiratory distress" in text and "nasal cannula" in text:
            add("acute respiratory failure with hypoxia", "secondary", pid, 0.72,
                "Hypoxia with supplemental oxygen indicates acute respiratory failure.")
        elif profile == "v2" and role == "lab" and re.search(r"sodium \d+ mmol/L \(L\)", text):
            add("hyponatremia", "secondary", pid, 0.66, "Low sodium on the metabolic panel.")
        elif (profile == "v1" and doc_type == "History and physical" and "Concern for sepsis" in text
              and _h(eid) % 10 < 4):
            add("sepsis", "principal", pid, 0.78, "Sepsis assessed on admission in the history and physical.")
    if any(c["term"] == "sepsis" and c["rationale"].startswith("Sepsis assessed") for c in out):
        for c in out:
            if c["role"] == "principal" and c["term"] != "sepsis":
                c["role"] = "secondary"
    return eid, out


class CodingStandIn(BaseLlm):
    profile: str = "v1"

    async def generate_content_async(self, llm_request: LlmRequest,
                                     stream: bool = False) -> AsyncGenerator[LlmResponse, None]:
        packet = "\n".join(p.text for c in llm_request.contents if c.role == "user"
                           for p in c.parts or [] if p.text)
        eid, cands = candidates(packet, self.profile)
        found = {}
        for c in llm_request.contents:
            for p in c.parts or []:
                if p.function_response and p.function_response.name == "search_codes":
                    q, m = _matches(p.function_response.response)
                    if m:
                        found[q] = m[0]["code"]
        terms = list(dict.fromkeys(c["term"] for c in cands))
        if any(t not in found for t in terms) and not found:
            calls = [types.Part(function_call=types.FunctionCall(name="search_codes", args={"term": t}))
                     for t in terms]
            yield LlmResponse(content=types.Content(role="model", parts=calls), usage_metadata=USAGE)
            return
        lines = {}
        for c in cands:
            code = found.get(c["term"])
            if not code:
                continue
            if code in lines:
                lines[code]["evidence"] += c["evidence"]
                if c["role"] == "principal":
                    lines[code]["role"] = "principal"
                continue
            lines[code] = {"code": code, "role": c["role"], "evidence": list(c["evidence"]),
                           "rationale": c["rationale"], "confidence": c["confidence"]}
        out = list(lines.values())
        if _h(eid) % 47 == 3 and len(out) > 1:          # cite a neighbouring stay's passage
            n = int(eid.split("-")[1])
            out[-1]["evidence"] = [re.sub(r"^E-\d+", f"E-{n + 1}", out[-1]["evidence"][0])]
        text = json.dumps({"encounter_id": eid, "codes": out})
        yield LlmResponse(content=types.Content(role="model", parts=[types.Part(text=text)]), usage_metadata=USAGE)


def offline_model(prompt_version: str) -> CodingStandIn:
    return CodingStandIn(model=f"stand-in-{prompt_version}", profile=prompt_version)
