"""The controls-as-code onboarding pipeline, writing one audit entry per action.

    async with Onboarding(models) as onboarding:
        await onboarding.run(application)

Vendors are reached through their MCP servers (started here, or at
IDENTITY_URL / SANCTIONS_URL). The audit trail is Listing 10.1's hash
chain; entries name the actor precisely and refer to evidence by ID and
hash, never by content. The account system's own record of each outcome is
kept separately, in outcomes, so that control C5 can reconcile the two.
"""
import hashlib
import json
import os
import sys
from contextlib import AsyncExitStack
from pathlib import Path

from google.adk.runners import InMemoryRunner
from google.genai import types
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from pydantic import ValidationError

from . import agents, checks, memo
from .analyst import decide
from .audit_log import append

LAB = Path(__file__).resolve().parents[1]


def sha(obj) -> str:
    text = obj if isinstance(obj, str) else json.dumps(obj, sort_keys=True)
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def person_ref(id_number: str) -> str:
    return "P-" + sha(id_number)[:10]            # people appear in the trail by reference only


class Onboarding:
    def __init__(self, models: dict | None = None, trail: list | None = None):
        self.models = models or {}
        self.trail = trail if trail is not None else []
        self.outcomes: dict[str, str] = {}
        self.files: dict[str, dict] = {}

    async def __aenter__(self):
        self.stack = AsyncExitStack()
        self.vendors = {}
        for name, script in [("identity", "identity_vendor_server.py"), ("sanctions", "sanctions_vendor_server.py")]:
            params = StdioServerParameters(command=sys.executable, args=[str(LAB / script), "--stdio"],
                                           env={**os.environ, "PYTHONPATH": str(LAB)})
            read, write = await self.stack.enter_async_context(stdio_client(params))
            session = await self.stack.enter_async_context(ClientSession(read, write))
            await session.initialize()
            self.vendors[name] = session
        self.runners = {k: InMemoryRunner(agent=make(self.models.get(k)), app_name=k)
                        for k, make in [("document", agents.document_agent), ("screening", agents.screening_agent),
                                        ("file", agents.file_agent)]}
        return self

    async def __aexit__(self, *exc):
        await self.stack.aclose()

    async def _vendor(self, name: str, tool: str, args: dict) -> dict:
        r = await self.vendors[name].call_tool(tool, args)
        return r.structured_content or json.loads(r.content[0].text)

    async def _agent(self, name: str, text: str, state: dict | None = None) -> tuple[str, dict]:
        runner = self.runners[name]
        session = await runner.session_service.create_session(app_name=name, user_id="kyc", state=state or {})
        final = ""
        try:
            async for event in runner.run_async(user_id="kyc", session_id=session.id,
                                                new_message=types.Content(role="user", parts=[types.Part(text=text)])):
                for p in event.content.parts if event.content else []:
                    if p.text:
                        final = p.text
        except ValidationError:
            # ADK checks output_schema itself and raises when the reply drifts outside it.
            # Keep the raw reply: the schema guardrail (step 3) rejects it and routes the file.
            pass
        session = await runner.session_service.get_session(app_name=name, user_id="kyc", session_id=session.id)
        return final, dict(session.state)

    def log(self, actor, action, case_id, **details):
        return append(self.trail, actor, action, case_id, **details)

    async def run(self, app: dict) -> str:
        cid, q, docs = app["case_id"], app["questionnaire"], app["documents"]
        self.log("upload_portal@1.0", "received", cid, documents={d["doc_id"]: d["sha256"] for d in docs},
                 questionnaire_sha256=sha(q))

        # Step 2: the document agent reads untrusted text and returns schema fields only.
        text = "\n\n".join(f"--- {d['doc_id']} ({d['type']}) ---\n{d['content']}" for d in docs)
        out, state = await self._agent("document", text)
        raw = state.get("extraction")
        if raw is None:
            try:
                raw = json.loads(out)
            except ValueError:
                raw = {}
        self.log(agents.DOC_AGENT, "extracted", cid, doc_sha256=[d["sha256"] for d in docs], fields_sha256=sha(raw))

        # Step 3: the schema guardrail. Step 4: reconcile, ownership, identity, screening.
        ex, schema_problems = checks.schema_check(raw)
        self.log(checks.SCHEMA_GUARDRAIL, "schema_checked", cid, passed=not schema_problems,
                 problems=schema_problems[:5])
        flags = checks.reconcile(ex, q) if ex else []
        ownership = checks.ownership_complete(ex, q) if ex else ["extraction unusable"]
        self.log(checks.RECONCILE_RULE, "reconciled", cid, flags=len(flags))
        self.log(checks.OWNERSHIP_RULE, "ownership_checked", cid, complete=not ownership, problems=len(ownership))
        identity = {}
        for o in q["owners"]:
            if o["pct"] >= 25 or o["control"]:
                r = await self._vendor("identity", "verify_identity",
                                       {"name": o["name"], "dob": o["dob"], "id_number": o["id_number"]})
                identity[person_ref(o["id_number"])] = r
                self.log("identity_vendor@mock-api v2", "identity_verified", cid, person=person_ref(o["id_number"]),
                         status=r["status"], reference=r["reference"])
        hits, refs = [], []
        for n, (name, dob, ref) in enumerate([(q["legal_name"], "", "business")] +
                                             [(o["name"], o["dob"], person_ref(o["id_number"])) for o in q["owners"]]):
            r = await self._vendor("sanctions", "screen_sanctions", {"name": name, "dob": dob})
            screen_ref = f"SCR-{cid}-{n}"
            refs.append(screen_ref)
            for h in r["hits"]:
                hits.append({**h, "applicant_name": name, "applicant_dob": dob, "screen_ref": screen_ref})
            self.log("sanctions_screen@mock-api v5", "screened", cid, subject=ref, screen_ref=screen_ref,
                     hits=len(r["hits"]), entries=[h["entry_id"] for h in r["hits"]])

        # Step 5: the screening agent analyses possible matches; it never clears them.
        for h in hits:
            analysis, _ = await self._agent("screening", f"Analyse this possible match. MATCH {json.dumps(h)}")
            h["analysis"] = analysis
            self.log(agents.SCREENING_AGENT, "match_analysed", cid, entry_id=h["entry_id"],
                     screen_ref=h["screen_ref"], analysis_sha256=sha(analysis))

        # Steps 6 and 7: the validated risk rule and routing, both code.
        formed = ex.formation_date if ex else app["submitted"]
        rating, factors = checks.risk_rating(q, formed, app["submitted"], len(hits))
        self.log(checks.RISK_RULE, "rated", cid, rating=rating, factors=factors)
        identity_ok = bool(identity) and all(v["status"] == "verified" for v in identity.values())
        decision, reasons = checks.route(schema_problems, flags, ownership, identity_ok, hits, rating)
        self.log(checks.ROUTING_RULE, "routed", cid, route=decision, reasons=reasons)
        f = {"business": {"legal_name": q["legal_name"], "naics": q["naics"], "purpose": q["business_purpose"],
                          "state": q["state"]},
             "owners": [{k: o[k] for k in ("name", "pct", "control")} for o in q["owners"]],
             "identity": identity, "screening": {"hits": hits, "refs": refs},
             "risk": {"rating": rating, "factors": factors, "rule": checks.RISK_RULE, "ref": f"RISK-{cid}"},
             "schema_problems": schema_problems, "reconcile_flags": flags, "ownership_problems": ownership,
             "evidence": {"formation": docs[0]["doc_id"], "register": docs[1]["doc_id"],
                          "ids": [d["doc_id"] for d in docs if d["type"] == "owner_id"] or [docs[0]["doc_id"]]},
             "route": decision, "route_reasons": reasons}
        self.files[cid] = f
        if decision == "open_by_rule":
            self.log("opening_rule@v4", "account_opened", cid, basis="all checks clean, risk low")
            self.outcomes[cid] = "opened"
            return "opened"

        # Step 8: the file agent's memo, under two guardrails. Steps 9-10: a person decides.
        evidence_ids = ({f["evidence"]["formation"], f["evidence"]["register"], *f["evidence"]["ids"], *refs,
                         f["risk"]["ref"]} | {v["reference"] for v in identity.values()})
        text, _ = await self._agent("file", "Write the KYC memo.", state={"case_file": json.dumps(f)})
        problems, leaked = memo.completeness(text, evidence_ids), memo.tipping_off(text)
        f["memo"] = text
        self.log(agents.FILE_AGENT, "memo_written", cid, memo_sha256=sha(text), complete=not problems,
                 problems=problems, blocked_phrases=len(leaked))
        final = "pending"
        for d in decide(cid, f):
            extra = {k: v for k, v in d.items() if k not in ("actor", "action")}
            self.log(d["actor"], d["action"], cid, **extra)
            final = {"approved": "opened", "declined": "declined", "info_requested": "pending_info"}.get(d["action"], final)
        if final == "opened":
            self.log("account_system@3.1", "account_opened", cid, basis="analyst approval")
        self.outcomes[cid] = final
        return final
