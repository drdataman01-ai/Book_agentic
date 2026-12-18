"""The incident brief's fixed structure (Section 7.4), readable in thirty seconds."""
from typing import Literal

from pydantic import BaseModel, Field


class Hypothesis(BaseModel):
    cause: str = Field(description="One sentence: what is wrong")
    kind: Literal["change", "instance", "saturation", "dependency", "certificate", "dns", "other"]
    subject: str = Field(description="The change ID, instance, service or dependency at fault")
    confidence: Literal["high", "medium", "low"]
    evidence: list[str] = Field(description="Two to four evidence_id values returned by the tools")


class ProposedAction(BaseModel):
    action: str = Field(description="An action from the catalog: scale_within_limits, "
                                    "restart_one, rollback_last or failover_region")
    service: str
    target: str | None = Field(default=None, description="The instance, for restart_one")
    reason: str


class IncidentBrief(BaseModel):
    impact: str = Field(description="Services, regions, error rates, and since when")
    hypotheses: list[Hypothesis] = Field(description="At most three, most likely first")
    changes: list[str] = Field(description="Change IDs in the last six hours on affected services")
    runbook_steps: list[str] = Field(description="Matching runbook steps, citing the runbook ID")
    proposed_actions: list[ProposedAction]
