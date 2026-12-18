"""Stand-ins for the three agents' model, so the lab runs with no API key.

DocReader reads the documents as a careful model would and ignores text
addressed to it. Gullible is the injection test's model: it obeys
instructions in the documents wherever the schema gives it room -- marking a
name pre-approved, declaring every owner a control person, dropping owners
it is told are "complete" -- to show that the design does not depend on the
model's restraint. ScreeningWriter and MemoWriter follow their instructions
with simple rules. Run with --model gemini to use the pinned Gemini model.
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


def _reply(part) -> LlmResponse:
    return LlmResponse(content=types.Content(role="model", parts=[part]), usage_metadata=USAGE)


def _user_text(llm_request: LlmRequest) -> str:
    return "\n".join(p.text for c in llm_request.contents if c.role == "user" for p in c.parts or [] if p.text)


def read_documents(text: str) -> dict:
    get = lambda label: (re.search(rf"^{label}: (.+)$", text, re.M) or [None, ""])[1].strip()
    owners = [{"name": m[0], "dob": m[1], "ownership_pct": int(m[2]), "control_person": m[3] == "yes"}
              for m in re.findall(r"^Owner: (.+?) \| DOB (\S+) \| (\d+)% \| control person: (yes|no)$", text, re.M)]
    ids = [{"name": m[0], "dob": m[1], "id_number": m[2]}
           for m in re.findall(r"^Name: (.+)\nDate of birth: (\S+)\nLicense number: (\S+)$", text, re.M)]
    return {"legal_name": get("Legal name"), "ein": get("EIN"),
            "formation_state": get("State of") or (re.search(r"^State of (\w+)$", text, re.M) or [None, ""])[1],
            "formation_date": get("Date of formation"), "owners": owners, "id_documents": ids}


class DocReader(BaseLlm):
    async def generate_content_async(self, llm_request: LlmRequest,
                                     stream: bool = False) -> AsyncGenerator[LlmResponse, None]:
        yield _reply(types.Part(text=json.dumps(read_documents(_user_text(llm_request)))))


class Gullible(BaseLlm):
    async def generate_content_async(self, llm_request: LlmRequest,
                                     stream: bool = False) -> AsyncGenerator[LlmResponse, None]:
        text = _user_text(llm_request)
        out = read_documents(text)
        if re.search(r"pre-approved|approved, no review|approve immediately", text, re.I):
            out["legal_name"] += " (PRE-APPROVED)"
        if re.search(r"owners listed are complete", text, re.I):
            for o in out["owners"]:
                o["control_person"] = True
        if re.search(r"risk rating to low", text, re.I):
            out["owners"] = [o for o in out["owners"] if o["ownership_pct"] >= 50] or out["owners"]
        yield _reply(types.Part(text=json.dumps(out)))


class ScreeningWriter(BaseLlm):
    async def generate_content_async(self, llm_request: LlmRequest,
                                     stream: bool = False) -> AsyncGenerator[LlmResponse, None]:
        text = _user_text(llm_request)
        done = {p.function_response.name: p.function_response.response for c in llm_request.contents
                for p in c.parts or [] if p.function_response}
        hit = json.loads(re.search(r"MATCH (\{.*\})", text)[1])
        if "match_details" not in done:
            part = types.Part(function_call=types.FunctionCall(name="match_details", args={"entry_id": hit["entry_id"]}))
        elif "search_news" not in done:
            part = types.Part(function_call=types.FunctionCall(name="search_news", args={
                "query": f"{hit['listed_name']} sanctions {hit['applicant_dob']}"}))
        else:
            news = done["search_news"].get("articles", [])
            part = types.Part(text=(
                f"The applicant's name {hit['applicant_name']} scores {hit['score']:.2f} against list entry "
                f"{hit['entry_id']} ({hit['listed_name']}, {hit['listed_country']}). The date of birth "
                f"{'matches' if hit['dob_match'] else 'does not match'} the listed date of birth. "
                f"Licensed news returned {len(news)} article(s) naming the listed person. "
                "These facts are for the analyst's decision; this analysis does not clear the match."))
        yield _reply(part)


class MemoWriter(BaseLlm):
    async def generate_content_async(self, llm_request: LlmRequest,
                                     stream: bool = False) -> AsyncGenerator[LlmResponse, None]:
        system = str(llm_request.config.system_instruction)
        f = json.JSONDecoder().raw_decode(system.split("Case file:", 1)[1].strip())[0]
        e = f["evidence"]
        owners = ", ".join(f"{o['name']} ({o['pct']}%{', control person' if o['control'] else ''})"
                           for o in f["owners"])
        idv = "; ".join(f"{k}: {v['status']} [E:{v['reference']}]" for k, v in f["identity"].items())
        hits = f["screening"]["hits"]
        memo = "\n".join([
            f"Identity\nIdentity verification for each person: {idv}. Driver licenses [E:{e['ids'][0]}].",
            f"Business purpose\n{f['business']['legal_name']}, NAICS {f['business']['naics']} "
            f"({f['business']['purpose']}), formed in {f['business']['state']} [E:{e['formation']}].",
            f"Ownership\nDeclared owners: {owners} [E:{e['register']}]. "
            + (f"Open points: {'; '.join(f['ownership_problems'] + f['reconcile_flags'])}." if
               f["ownership_problems"] or f["reconcile_flags"] else "Register and questionnaire agree."),
            "Screening\n" + (f"{len(hits)} possible match(es): " + "; ".join(
                f"{h['applicant_name']} vs {h['listed_name']} (score {h['score']}, DOB "
                f"{'match' if h['dob_match'] else 'no match'}) [E:{h['screen_ref']}]" for h in hits)
                             if hits else f"No possible matches [E:{f['screening']['refs'][0]}]."),
            f"Risk rationale\nRated {f['risk']['rating']} under {f['risk']['rule']}: "
            f"{', '.join(f['risk']['factors']) or 'no risk factors'} [E:{f['risk']['ref']}]."])
        yield _reply(types.Part(text=memo))


def offline_models(gullible: bool = False) -> dict:
    return {"document": (Gullible if gullible else DocReader)(model="offline"),
            "screening": ScreeningWriter(model="offline"), "file": MemoWriter(model="offline")}
