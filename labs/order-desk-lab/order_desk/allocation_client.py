"""The order desk's side of the contract with the allocation agent (Section 13.1).

Every call starts an A2A task without waiting for it, follows its state, and
stops at a deadline. Past the deadline the desk falls back: it reports what it
knows and that operations will confirm stock separately. The task keeps running
on operations' side, and the desk can collect its result later (collect).
Every task carries the desk's identity, the rep it acts for and the calling
department's cost center in its metadata.

Lab step 4: outcome is a skeleton; `python use_solution.py` copies in the completed version.
"""
import asyncio
import json
import os
import time
import uuid

import httpx
from a2a.client import ClientConfig, create_client
from a2a.types import GetTaskRequest, Message, Part, Role, SendMessageRequest, TaskState

ALLOCATION_URL = os.environ.get("ALLOCATION_URL", "http://localhost:8094")
DEADLINE_S = float(os.environ.get("DEADLINE_S", "15"))   # the lab's seconds stand for the contract's minutes
CALLER, COST_CENTER = "order-desk@sales", "SALES-ORDERDESK"
DONE = {TaskState.TASK_STATE_COMPLETED, TaskState.TASK_STATE_FAILED, TaskState.TASK_STATE_REJECTED,
        TaskState.TASK_STATE_CANCELED}


def _headers():
    """On Cloud Run, an ID token for the allocation service; locally, nothing."""
    audience = os.environ.get("ALLOCATION_AUDIENCE")
    if not audience:
        return {}
    import google.auth.transport.requests
    from google.oauth2 import id_token
    return {"Authorization": "Bearer " + id_token.fetch_id_token(google.auth.transport.requests.Request(), audience)}


def _result(task) -> dict:
    texts = [p.text for a in task.artifacts for p in a.parts if p.text]
    texts += [p.text for p in task.status.message.parts if p.text] if task.HasField("status") and task.status.HasField("message") else []
    for t in reversed(texts):
        if t.startswith("RESULT "):
            return json.loads(t[len("RESULT "):])
    return {"status": "failed", "reason": (texts or ["no result"])[-1]}


def outcome(task, elapsed_s: float, deadline_s: float) -> dict | None:
    """What the desk does with the task's state now: a result to return, or None to keep waiting.

    A finished task gives its result. A task waiting for input means a planner is deciding.
    Past the deadline, the desk falls back without promising anything.
    """
    # SKELETON (Lab step 4). If task.status.state is in DONE, return _result(task). If it is
    # TaskState.TASK_STATE_INPUT_REQUIRED, return {"status": "planner_needed", "task_id": ..., "message": ...}.
    # If elapsed_s is past deadline_s, return {"status": "pending", "task_id": ..., "message": ...} telling
    # the model that operations will confirm stock separately and not to promise quantities.
    # Otherwise return None to keep waiting.
    raise NotImplementedError("Lab step 4: write outcome (see solution/allocation_client.py)")


async def call(kind: str, payload: dict, rep: str, dry_run: bool = False, deadline_s: float | None = None,
               caller: str = CALLER, cost_center: str = COST_CENTER) -> dict:
    """Send ALLOCATE or CONFIRM; return the result, or a fallback once the deadline passes.

    caller and cost_center are fixed for the order desk; contract_test.py overrides them to
    show what operations does with a caller it does not know or a task with no cost center.
    """
    deadline_s = DEADLINE_S if deadline_s is None else deadline_s
    started = time.monotonic()
    async with httpx.AsyncClient(timeout=30, headers=_headers()) as http:
        client = await create_client(ALLOCATION_URL, client_config=ClientConfig(httpx_client=http, streaming=False))
        req = SendMessageRequest(message=Message(role=Role.ROLE_USER, message_id=uuid.uuid4().hex,
                                                 parts=[Part(text=f"{kind} {json.dumps(payload)}")]))
        req.configuration.return_immediately = True
        req.metadata.update({"caller": caller, "on_behalf_of": rep, "cost_center": cost_center, "dry_run": dry_run})
        task = None
        async for event in client.send_message(req):
            task = event.task
        while (out := outcome(task, time.monotonic() - started, deadline_s)) is None:
            await asyncio.sleep(0.2)
            task = await client.get_task(GetTaskRequest(id=task.id))
    out["elapsed_s"] = round(time.monotonic() - started, 2)
    return out


async def collect(task_id: str) -> dict:
    """Fetch the result of a task that missed its deadline."""
    async with httpx.AsyncClient(timeout=30, headers=_headers()) as http:
        client = await create_client(ALLOCATION_URL, client_config=ClientConfig(httpx_client=http, streaming=False))
        task = await client.get_task(GetTaskRequest(id=task_id))
        return _result(task) if task.status.state in DONE else {"status": "pending", "task_id": task_id}
