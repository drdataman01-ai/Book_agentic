"""The shape of what the coding agent must return. Anything else is an exception.

The agent replies with JSON only. Code parses it into a Proposal; a reply
that does not parse is written to out_exceptions as UNPARSEABLE, with the
first 300 characters of the reply as detail, and the stay goes to a coder.
"""
import json
import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class CodeLine(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(pattern=r"^[A-Z][0-9][0-9A-Z](\.[0-9A-Z]{1,4})?$")
    role: Literal["principal", "secondary"]
    evidence: list[str] = Field(max_length=6, description="passage IDs from the snapshot, such as E-10042-D5.p2")
    rationale: str = Field(max_length=300)
    confidence: float = Field(ge=0, le=1)


class Proposal(BaseModel):
    model_config = ConfigDict(extra="forbid")
    encounter_id: str
    codes: list[CodeLine] = Field(max_length=25)


def parse(text: str) -> Proposal:
    """Parse the agent's reply, tolerating a ```json fence around it."""
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON object in the reply")
    return Proposal.model_validate(json.loads(m.group(0)))
