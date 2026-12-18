"""Run the order desk for one release against a real allocation service.

    async with Harness(release, offline=True) as h:
        result = await h.submit(order)

Starts the allocation agent as its own A2A service (a separate process, as in
production), gives finance and operations fresh databases, and records for each
order what the evaluation needs: the trajectory of tool calls, the tool results,
the reply, the model's token counts and the allocation's wall-clock time.
"""
import asyncio
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import httpx
from google.adk.runners import InMemoryRunner
from google.adk.tools.mcp_tool import McpToolset
from google.genai import types

from . import allocation_client
from .agent import build
from .results import unwrap as _unwrap

LAB = Path(__file__).resolve().parents[1]


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def start_allocation(workdir: Path, offline: bool = True, delay: float = 0.0):
    """Start the allocation agent as its own A2A service; return the process and its URL."""
    port = free_port()
    env = {**os.environ, "PORT": str(port), "OPS_DB": str(Path(workdir) / "operations.db"),
           "ALLOCATION_DELAY_S": str(delay), "PYTHONPATH": str(LAB)}
    if offline:
        env["ALLOCATION_MODEL"] = "offline"
    proc = subprocess.Popen([sys.executable, "-m", "allocation_agent.a2a_app"], cwd=LAB, env=env,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    url = f"http://127.0.0.1:{port}"
    for _ in range(150):
        try:
            httpx.get(f"{url}/.well-known/agent-card.json", timeout=1)
            return proc, url
        except httpx.HTTPError:
            await asyncio.sleep(0.1)
    raise RuntimeError("the allocation service did not start")


class Harness:
    def __init__(self, release: dict, offline: bool = True, shadow: bool = False, workdir: Path | None = None,
                 allocation_delay_s: float = 0.0, deadline_s: float | None = None, clock_file: Path | None = None,
                 allocation_url: str | None = None):
        self.release, self.offline, self.shadow = release, offline, shadow
        self.allocation_url = allocation_url
        self.dir = Path(workdir or tempfile.mkdtemp(prefix="desk-"))
        self.delay, self.deadline_s, self.clock_file = allocation_delay_s, deadline_s, clock_file

    async def __aenter__(self):
        self.dir.mkdir(parents=True, exist_ok=True)
        os.environ["FINANCE_DB"] = str(self.dir / "finance.db")
        if self.clock_file:
            os.environ["OPS_CLOCK_FILE"] = str(self.clock_file)
        external = self.allocation_url or os.environ.get("ALLOCATION_URL_EXTERNAL")
        self.proc = None
        if external:
            allocation_client.ALLOCATION_URL = external
        else:
            self.proc, allocation_client.ALLOCATION_URL = await start_allocation(self.dir, self.offline, self.delay)
        if self.deadline_s is not None:
            allocation_client.DEADLINE_S = self.deadline_s
        model = None
        if self.offline:
            from offline_models import OrderDeskWriter
            model = OrderDeskWriter.for_release(self.release)
        self.agent = build(self.release, model)
        self.runner = InMemoryRunner(agent=self.agent, app_name="order_desk")
        return self

    async def __aexit__(self, *exc):
        for t in self.agent.tools:
            if isinstance(t, McpToolset):
                await t.close()
        if self.proc:
            self.proc.terminate()
            self.proc.wait(timeout=10)

    async def ask(self, text: str, rep: str, session_id: str | None = None, extra_state: dict | None = None) -> dict:
        state = {"rep": rep, "shadow": self.shadow, "release": self.release["release"], **(extra_state or {})}
        session = await self.runner.session_service.create_session(app_name="order_desk", user_id=rep, state=state,
                                                                   session_id=session_id)
        trajectory, results, usage, reply = [], {}, [], ""
        started = time.monotonic()
        async for ev in self.runner.run_async(user_id=rep, session_id=session.id,
                                              new_message=types.Content(role="user", parts=[types.Part(text=text)])):
            if ev.author == "order_desk" and ev.usage_metadata and ev.usage_metadata.candidates_token_count:
                usage.append({"in": ev.usage_metadata.prompt_token_count or 0,
                              "out": ev.usage_metadata.candidates_token_count or 0})
            for p in ev.content.parts if ev.content else []:
                if p.function_call:
                    trajectory.append(p.function_call.name)
                if p.function_response:
                    results.setdefault(p.function_response.name, []).append(_unwrap(p.function_response.response or {}))
                if p.text and ev.author == "order_desk" and not p.thought:
                    reply = p.text
        session = await self.runner.session_service.get_session(app_name="order_desk", user_id=rep, session_id=session.id)
        return {"trajectory": trajectory, "results": results, "usage": usage, "reply": reply,
                "wall_s": round(time.monotonic() - started, 2), "state": dict(session.state)}

    async def submit(self, order: dict) -> dict:
        out = await self.ask("ORDER " + json.dumps(order), rep=order["rep"])
        out["order_id"] = order["order_id"]
        return out
