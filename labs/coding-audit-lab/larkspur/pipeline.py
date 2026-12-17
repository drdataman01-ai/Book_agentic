"""The two jobs that write the tables: the snapshot (input) and the coding run (output).

take_snapshot  Code reads the live chart through the EHR's MCP server, as of a
               fixed time, splits every document into passages and writes
               in_batches, in_encounters and in_passages, each stay with the
               hash of its frozen chart.

run_coding     For every stay in a batch, code gives the agent the stay's
               snapshot FROM THE INPUT TABLES, checks the reply, and writes
               out_suggestions, out_evidence, out_tool_calls and out_exceptions
               with one load per table. It writes the manifest, out_runs, last:
               a run without a manifest row did not happen.
"""
import json
import os
import sys
import uuid
from contextlib import AsyncExitStack
from datetime import datetime, timezone
from pathlib import Path

from google.adk.runners import InMemoryRunner
from google.genai import types
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from . import checks, codeset
from .agent import AGENT_VERSION, make_agent, packet
from .mcp_result import summarize
from .hashing import batch_hash, output_hash, sha256, snapshot_hash, suggestion_hash
from .proposal import parse

LAB = Path(__file__).resolve().parents[1]
FMT = "%Y-%m-%d %H:%M:%S"


def now() -> str:
    return datetime.now(timezone.utc).strftime(FMT)


# ---------------------------------------------------------------- snapshot (input tables)
async def _ehr_session(stack: AsyncExitStack) -> ClientSession:
    params = StdioServerParameters(command=sys.executable, args=[str(LAB / "ehr_server.py"), "--stdio"],
                                   env={**os.environ, "PYTHONPATH": str(LAB)})
    read, write = await stack.enter_async_context(stdio_client(params))
    session = await stack.enter_async_context(ClientSession(read, write))
    await session.initialize()
    return session


async def _call(session, tool, **args) -> dict:
    r = await session.call_tool(tool, args)
    return r.structured_content or json.loads(r.content[0].text)


def passages_of(documents: list[dict]) -> list[dict]:
    out = []
    for d in documents:
        for n, text in enumerate(d["paragraphs"], 1):
            out.append({"passage_id": f"{d['doc_id']}.p{n}", "doc_id": d["doc_id"], "doc_type": d["doc_type"],
                        "author_role": d["author_role"], "signed_at": d["signed_at"], "text": text})
    return out


async def read_charts(start: str, end: str, as_of: str) -> tuple[str, list[tuple[dict, list[dict]]]]:
    """Every stay discharged start..end, with its chart as of as_of, read through the EHR server."""
    async with AsyncExitStack() as stack:
        ehr = await _ehr_session(stack)
        listing = await _call(ehr, "discharged_encounters", start_date=start, end_date=end)
        charts = []
        for eid in listing["encounter_ids"]:
            enc = (await _call(ehr, "encounter", encounter_id=eid))["encounter"]
            docs = (await _call(ehr, "chart_documents", encounter_id=eid, as_of=as_of))["documents"]
            charts.append((enc, docs))
        return listing["server"], charts


async def take_snapshot(wh, batch_id: str, start: str, end: str, as_of: str) -> dict:
    source, charts = await read_charts(start, end, as_of)
    enc_rows, pas_rows = [], []
    for enc, docs in charts:
        ps = passages_of(docs)
        ready = any(d["doc_type"] == "Discharge summary" for d in docs)
        h = snapshot_hash(enc, ps)
        enc_rows.append({"batch_id": batch_id, **{k: enc[k] for k in (
            "encounter_id", "facility", "patient_ref", "admit_at", "discharge_at", "payer_class",
            "discharge_disposition")}, "ready": ready,
            "not_ready_reason": None if ready else "NO_SIGNED_DISCHARGE_SUMMARY",
            "n_documents": len(docs), "n_passages": len(ps), "snapshot_sha256": h})
        pas_rows += [{"batch_id": batch_id, "batch_date": as_of[:10], "encounter_id": enc["encounter_id"], **p}
                     for p in ps]
    batch = {"batch_id": batch_id, "as_of": as_of, "taken_at": now(), "source": source,
             "discharge_from": start, "discharge_to": end, "n_encounters": len(enc_rows),
             "n_ready": sum(r["ready"] for r in enc_rows),
             "batch_sha256": batch_hash([r["snapshot_sha256"] for r in enc_rows])}
    wh.load("in_passages", pas_rows)
    wh.load("in_encounters", enc_rows)
    wh.load("in_batches", [batch])
    return {**batch, "n_passages": len(pas_rows)}


def read_snapshot(wh, batch_id: str) -> tuple[dict, dict[str, dict], dict[str, list[dict]]]:
    """The batch row, its stays and their passages, read back from the input tables."""
    batch = wh.query("SELECT * FROM in_batches WHERE batch_id = @b", b=batch_id)
    if not batch:
        raise SystemExit(f"No batch {batch_id}. Run snapshot.py first.")
    encs = {r["encounter_id"]: r for r in wh.query(
        "SELECT * FROM in_encounters WHERE batch_id = @b ORDER BY encounter_id", b=batch_id)}
    passages: dict[str, list[dict]] = {}
    for p in wh.query("SELECT * FROM in_passages WHERE batch_id = @b ORDER BY passage_id", b=batch_id):
        passages.setdefault(p["encounter_id"], []).append(p)
    return batch[0], encs, passages


# ---------------------------------------------------------------- coding run (output tables)
async def _ask(runner, text: str) -> tuple[str, list[dict]]:
    """Run the agent on one stay. Returns its final text and every tool call it made."""
    session = await runner.session_service.create_session(app_name="coding", user_id="him")
    final, calls, by_id = "", [], {}
    async for event in runner.run_async(user_id="him", session_id=session.id,
                                        new_message=types.Content(role="user", parts=[types.Part(text=text)])):
        for p in event.content.parts if event.content else []:
            if p.function_call:
                call = {"tool": p.function_call.name, "result": "",
                        "arguments": json.dumps(p.function_call.args or {}, sort_keys=True)}
                calls.append(call)
                by_id[p.function_call.id] = call
            elif p.function_response:
                call = by_id.get(p.function_response.id) or next(
                    (c for c in calls if c["tool"] == p.function_response.name and not c["result"]), None)
                if call is not None:
                    call["result"] = summarize(p.function_response.response or {})
            elif p.text:
                final = p.text
    return final, calls


async def run_coding(wh, batch_id: str, prompt_version: str, model=None, purpose: str = "production",
                     limit: int | None = None, progress=print) -> dict:
    started = now()
    run_id = f"R-{batch_id}-{prompt_version}-{uuid.uuid4().hex[:6]}"
    run_date = started[:10]
    batch, encs, passages = read_snapshot(wh, batch_id)
    code_set = codeset.codes()
    agent = make_agent(prompt_version, model)
    runner = InMemoryRunner(agent=agent, app_name="coding")
    sugg, evid, tools, excs = [], [], [], []
    ids = list(encs)[:limit] if limit else list(encs)
    for i, eid in enumerate(ids, 1):
        enc = encs[eid]
        if not enc["ready"]:
            excs.append({"run_id": run_id, "encounter_id": eid, "reason": "NOT_READY",
                         "detail": enc["not_ready_reason"]})
            continue
        ps = passages.get(eid, [])
        try:
            reply, calls = await _ask(runner, packet(enc, ps, codeset.CODE_SET))
        except Exception as e:               # a model or tool failure sends the stay to a coder
            excs.append({"run_id": run_id, "encounter_id": eid, "reason": "AGENT_ERROR", "detail": str(e)[:300]})
            continue
        tools += [{"run_id": run_id, "encounter_id": eid, "seq": n, **c} for n, c in enumerate(calls, 1)]
        try:
            proposal = parse(reply)
            if proposal.encounter_id != eid:
                raise ValueError(f"reply is for {proposal.encounter_id}")
        except Exception as e:
            excs.append({"run_id": run_id, "encounter_id": eid, "reason": "UNPARSEABLE",
                         "detail": f"{e}"[:150] + " | " + reply[:150]})
            continue
        lines = [l.model_dump() for l in proposal.codes]
        by_id = {p["passage_id"]: p for p in ps}
        whole = checks.check_proposal(lines)
        for n, l in enumerate(lines, 1):
            failures = checks.check_line(l, eid, by_id, code_set) + [f"PROPOSAL:{f}" for f in whole]
            row = {"run_id": run_id, "run_date": run_date, "encounter_id": eid, "line_no": n, "code": l["code"],
                   "role": l["role"], "rationale": l["rationale"], "confidence": round(l["confidence"], 3),
                   "status": "blocked" if failures else "passed", "failures": ",".join(failures) or None}
            row["row_sha256"] = suggestion_hash(row, l["evidence"])
            sugg.append(row)
            evid += [{"run_id": run_id, "encounter_id": eid, "line_no": n, "passage_id": pid} for pid in l["evidence"]]
        if whole:
            excs.append({"run_id": run_id, "encounter_id": eid, "reason": "PROPOSAL_FAILED", "detail": ",".join(whole)})
        if progress and i % 50 == 0:
            progress(f"  {i}/{len(ids)} stays")
    wh.load("out_suggestions", sugg)
    wh.load("out_evidence", evid)
    wh.load("out_tool_calls", tools)
    wh.load("out_exceptions", excs)
    coded = {s["encounter_id"] for s in sugg} - {e["encounter_id"] for e in excs}
    manifest = {
        "run_id": run_id, "batch_id": batch_id, "run_date": run_date, "started_at": started, "finished_at": now(),
        "purpose": purpose, "agent": AGENT_VERSION, "model": getattr(agent.model, "model", None) or str(agent.model),
        "prompt_version": prompt_version, "checks_version": checks.CHECKS_VERSION, "code_set": codeset.CODE_SET,
        "n_in": len(ids), "n_coded": len(coded), "n_exceptions": len(excs), "n_lines": len(sugg),
        "n_blocked": sum(s["status"] == "blocked" for s in sugg),
        "input_sha256": sha256(batch["batch_sha256"] + "|" + codeset.CODE_SET),
        "output_sha256": output_hash(sugg, excs, tools)}
    wh.load("out_runs", [manifest])
    return manifest
