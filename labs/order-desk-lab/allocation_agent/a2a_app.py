"""Serve the allocation agent over A2A.

    python -m allocation_agent.a2a_app                 # http://localhost:8094, card at /.well-known/agent-card.json
    ALLOCATION_DELAY_S=30 python -m allocation_agent.a2a_app      # a slow neighbor
    ALLOCATION_MODEL=offline python -m allocation_agent.a2a_app   # the stand-in model, no API key

The card's URL is rewritten from A2A_URL when the service runs on Cloud Run.
"""
import json
import os
from pathlib import Path

import uvicorn
from a2a.types import AgentCard
from google.adk.a2a.utils.agent_to_a2a import to_a2a
from google.protobuf.json_format import ParseDict

from allocation_agent.agent import build

CARD = Path(__file__).with_name("agent_card.json")


def app(model=None):
    card = json.loads(CARD.read_text())
    port = int(os.environ.get("PORT", "8094"))
    card["supportedInterfaces"][0]["url"] = os.environ.get("A2A_URL", f"http://localhost:{port}/")
    if model is None and os.environ.get("ALLOCATION_MODEL") == "offline":
        from offline_models import AllocationWriter
        model = AllocationWriter()
    return to_a2a(build(model), port=port, agent_card=ParseDict(card, AgentCard(), ignore_unknown_fields=True))


if __name__ == "__main__":
    uvicorn.run(app(), host="0.0.0.0", port=int(os.environ.get("PORT", "8094")), log_level="warning")
