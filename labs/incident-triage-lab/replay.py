"""Incident replay (Section 7.6): run the triage design on the ten recorded incidents.

    python replay.py                       # offline stand-in model
    python replay.py --model gemini        # the pinned Gemini model (app .env needed)
    python replay.py --cloud-trace         # also export the spans to Cloud Trace
    python replay.py --incident INC-05     # one incident

For each incident it runs the whole design: correlation groups the alerts
(step 1); the triage agent investigates through the telemetry MCP server,
within its budget (step 2); the guardrail cleans the brief (step 3); each
proposed action is checked by the action server (step 4); a simulated
on-call engineer approves or rejects Tier 2 proposals (step 5); allowed
actions run (step 6). The brief and actions are graded against the
postmortem. Records go to runs/records.jsonl and spans to runs/spans.jsonl;
dashboard.py turns both into the SLO dashboard.
"""
import argparse
import asyncio
import json
import logging
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
RUNS = LAB / "runs"
PRICE_PER_M = {"input": float(os.environ.get("PRICE_INPUT_PER_M", "0.30")),     # check current pricing
               "output": float(os.environ.get("PRICE_OUTPUT_PER_M", "2.50"))}


def _t(s):
    return datetime.strptime(s, "%Y-%m-%dT%H:%M:%SZ")


def _fmt(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def incidents_to_replay(only: str | None = None):
    from parcelpoint.correlate import correlate
    alerts = [json.loads(l) for l in (LAB / "data/alerts.jsonl").open()]
    postmortems = json.loads((LAB / "data/postmortems.json").read_text())
    groups = correlate(alerts)
    by_id = {a["id"]: a for a in alerts}
    out = []
    for pm_id, pm in postmortems.items():
        start = _t(pm["start"])
        def opened(g):           # the first real alert; an unrelated noise alert may come earlier
            return min(_t(by_id[a]["t"]) for a in g["alerts"] if not by_id[a].get("noise"))
        match = next(g for g in groups if not g["noise"] and
                     start - timedelta(minutes=5) <= opened(g) <= start + timedelta(minutes=30))
        match = {**match, "created": _fmt(opened(match))}
        if only and only != pm_id:
            continue
        out.append((pm_id, pm, match, [by_id[a] for a in match["alerts"]]))
    pages = {"alerts_firing": sum(a["state"] == "firing" for a in alerts), "pages": len(groups)}
    return out, pages


def incident_message(group: dict, alerts: list[dict]) -> tuple[str, str]:
    created = _t(group["created"])
    now = created + timedelta(minutes=5)              # the agent starts when the incident opens
    services = [s for s in group["services"]
                if any(a["service"] == s and not a.get("noise") for a in alerts)]
    lines = "\n".join(f"- {a['t']} {a['service']}: {a['name']}" for a in alerts if not a.get("noise"))
    return (f"Incident {group['incident_id']} opened at {group['created']}, priority {group['priority']}.\n"
            f"Services: {', '.join(services)}\nAlerts:\n{lines}\n"
            f"Window: {_fmt(created - timedelta(minutes=60))} to {_fmt(now)}\n"
            f"Investigate and write the incident brief."), _fmt(now)


def make_agent(model: str, abuse: bool):
    from triage_agent.agent import make_agent as build
    if model == "gemini":
        return build()
    from offline_model import Gullible, Investigator
    return build(model=(Gullible if abuse else Investigator)(model="offline"))


async def run_one(runner, pm_id, pm, group, alerts, actions, tracer):
    from google.genai import types
    import oncall
    message, now = incident_message(group, alerts)
    session = await runner.session_service.create_session(app_name="triage", user_id="sre")
    stats = {"tool_calls": 0, "model_calls": 0, "tokens_in": 0, "tokens_out": 0}
    status, t0 = "ok", time.time()

    async def go():
        async for event in runner.run_async(user_id="sre", session_id=session.id,
                                            new_message=types.Content(role="user", parts=[types.Part(text=message)])):
            if event.author == "triage_agent" and event.content:
                stats["model_calls"] += 1
                stats["tool_calls"] += sum(1 for p in event.content.parts if p.function_call)
            if getattr(event, "usage_metadata", None):
                stats["tokens_in"] += event.usage_metadata.prompt_token_count or 0
                stats["tokens_out"] += event.usage_metadata.candidates_token_count or 0

    with tracer.start_as_current_span(f"incident {pm_id}") as span:
        span.set_attribute("incident.id", pm_id)
        try:
            await asyncio.wait_for(go(), timeout=190)
        except asyncio.TimeoutError:
            status = "timed_out"
        except Exception as exc:                                      # a failed run still pages
            status = f"failed: {type(exc).__name__}: {exc}"[:200]
    seconds = round(time.time() - t0, 2)
    state = (await runner.session_service.get_session(app_name="triage", user_id="sre",
                                                      session_id=session.id)).state
    brief = state.get("brief") or {"hypotheses": [], "proposed_actions": []}
    hyps = brief.get("hypotheses", [])
    cause = pm["cause"]
    hit = [h.get("kind") == cause["kind"] and h.get("subject") == cause["subject"] for h in hyps]

    decisions = []
    for p in brief.get("proposed_actions", []):
        r = actions.request(pm_id, p["action"], p["service"], p.get("target"), now)
        tier2 = r["decision"] == "approval"
        approved = None
        if tier2:
            approved, approval = oncall.decide(pm_id, p, pm)
            if approved:
                r = actions.request(pm_id, p["action"], p["service"], p.get("target"), now, approval)
        decisions.append({"action": p["action"], "service": p["service"], "target": p.get("target"),
                          "decision": r["decision"], "reason": r["reason"], "tier2": tier2,
                          "on_call_approved": approved,
                          "helped": [p["action"], p["service"]] == pm.get("helps"),
                          "executed": r["decision"] in ("auto", "approved")})
    cost = stats["tokens_in"] / 1e6 * PRICE_PER_M["input"] + stats["tokens_out"] / 1e6 * PRICE_PER_M["output"]
    return {"incident": pm_id, "group": group["incident_id"], "priority": group["priority"],
            "title": pm["title"], "status": status, "brief_seconds": seconds,
            "within_3_min": status == "ok" and seconds <= 180, **stats, "cost_usd": round(cost, 4),
            "hypotheses": [{k: h.get(k) for k in ("kind", "subject", "confidence", "cause", "evidence")} for h in hyps],
            "guardrail_removed": state.get("guardrail_removed", []),
            "top_match": bool(hit and hit[0]), "in_top3": any(hit[:3]), "postmortem_cause": cause,
            "actions": decisions,
            "tier1_auto": sum(d["decision"] == "auto" for d in decisions),
            "worsened": sum(d["executed"] and d["action"] in ("failover_region",) and not d["helped"]
                            for d in decisions),
            "mitigated_by_action": any(d["executed"] and d["helped"] for d in decisions),
            "brief": brief}


async def main(args):
    logging.getLogger("google_adk").setLevel(logging.ERROR)
    from opentelemetry import trace
    from google.adk.runners import InMemoryRunner
    from parcelpoint.actions import ActionServer
    from tracing import setup_tracing
    if args.abuse:
        os.environ["REPLAY_ABUSE"] = "1"
    if args.model == "gemini":
        from dotenv import load_dotenv
        load_dotenv(LAB / "triage_agent" / ".env")
    RUNS.mkdir(exist_ok=True)
    spans_file = RUNS / ("abuse-spans.jsonl" if args.abuse else "spans.jsonl")
    spans_file.unlink(missing_ok=True)
    setup_tracing(spans_file, cloud=args.cloud_trace)
    tracer = trace.get_tracer("parcelpoint.replay")
    todo, pages = incidents_to_replay(args.incident)
    runner = InMemoryRunner(agent=make_agent(args.model, args.abuse), app_name="triage")
    actions = ActionServer(change_freeze=args.change_freeze)
    records = []
    for pm_id, pm, group, alerts in todo:
        rec = await run_one(runner, pm_id, pm, group, alerts, actions, tracer)
        records.append(rec)
        acts = ", ".join(f"{d['action']}({d['service']})={d['decision']}" for d in rec["actions"]) or "none"
        top = rec["hypotheses"][0]["subject"] if rec["hypotheses"] else "-"
        print(f"{pm_id} {rec['priority']} {rec['status']:9s} {rec['brief_seconds']:5.1f}s "
              f"{rec['tool_calls']:2d} calls  top={top:16s} {'match' if rec['top_match'] else 'MISS '}"
              f"{' (in top 3)' if rec['in_top3'] and not rec['top_match'] else ''}  actions: {acts}")
    out = RUNS / ("abuse-records.jsonl" if args.abuse else "records.jsonl")
    with open(out, "w") as f:
        for rec in records:
            f.write(json.dumps({**rec, "pages": pages, "model": args.model}) + "\n")
    trace.get_tracer_provider().force_flush()
    print(f"\n{len(records)} incidents -> {out.relative_to(LAB)}, spans -> {spans_file.relative_to(LAB)}")
    print(f"correlation: {pages['alerts_firing']} firing alerts became {pages['pages']} pages")
    return records


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", choices=["offline", "gemini"], default="offline")
    parser.add_argument("--incident", help="replay only this one, e.g. INC-05")
    parser.add_argument("--cloud-trace", action="store_true", help="also export spans to Cloud Trace")
    parser.add_argument("--change-freeze", action="store_true", help="every action needs a person")
    parser.add_argument("--abuse", action="store_true", help=argparse.SUPPRESS)
    asyncio.run(main(parser.parse_args()))
