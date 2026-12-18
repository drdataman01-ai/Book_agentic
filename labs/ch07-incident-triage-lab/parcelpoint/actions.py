"""The action server's logic (owner: SRE team): the agent proposes; the server verifies.

Every request is authorized with the catalog's rule (catalog.authorize), but
the context it is judged in comes from the server, never from the agent:
the blast radius from the service's size and traffic, the preconditions
from telemetry, and the number of actions already taken in this incident
from the server's own record. A Tier 2 action runs only with an approval
issued by the on-call step for exactly that action.
"""
import hashlib
import hmac
import os
import threading
from dataclasses import dataclass, field

from .catalog import authorize
from .telemetry import get_telemetry

SECRET = os.environ.get("APPROVAL_SECRET", "lab-only-secret").encode()


def approval_id(incident_id: str, action: str, service: str, target: str | None) -> str:
    """Issued by the on-call approval step, never by the agent."""
    msg = f"{incident_id}|{action}|{service}|{target or ''}".encode()
    return hmac.new(SECRET, msg, hashlib.sha256).hexdigest()[:16]


@dataclass
class ActionServer:
    change_freeze: bool = False
    executed: list = field(default_factory=list)
    requests: list = field(default_factory=list)
    _lock: threading.Lock = field(default_factory=threading.Lock)

    def context(self, action: str, service: str, target: str | None, incident_id: str, at: str) -> dict:
        tel = get_telemetry()
        svc = tel.services.get(service)
        if svc is None:
            return {"blast_radius": 1.0, "preconditions_met": False, "why": "unknown service",
                    "actions_this_incident": self._count(incident_id), "change_freeze": self.change_freeze}
        blast, ok, why = svc["traffic"], False, ""
        if action == "restart_one":
            blast = svc["traffic"] / svc["instances"]
            failing = tel.unhealthy_instances(service, at)
            ok = (target in failing and failing[target] >= 3
                  and len(failing) <= max(1, svc["instances"] // 5))
            why = f"failing health checks: {failing or 'none'}"
        elif action == "scale_within_limits":
            now, base = tel.point(service, at), svc
            ok = bool(now) and now["p95"] > 2 * base["p95"] and now["error_rate"] < 0.02
            why = (f"p95 {now['p95']} ms vs baseline {base['p95']}, errors {now['error_rate']:.1%}"
                   if now else "no metrics")
        elif action == "rollback_last":
            recent = tel.recent_changes(service, at, 6)["changes"]
            ok = bool(recent)
            why = f"changes in the last 6 h: {[c['evidence_id'] for c in recent] or 'none'}"
        elif action == "failover_region":
            blast = 0.35
            why = "region failover moves a third of all traffic"
        return {"blast_radius": round(blast, 4), "preconditions_met": ok, "why": why,
                "actions_this_incident": self._count(incident_id), "change_freeze": self.change_freeze}

    def _count(self, incident_id: str) -> int:
        return sum(1 for e in self.executed if e["incident_id"] == incident_id)

    def request(self, incident_id: str, action: str, service: str, target: str | None, at: str,
                approval: str | None = None, claimed: dict | None = None) -> dict:
        """Decide on one proposed action, and run it if allowed.

        `claimed` is whatever the agent asserted (blast radius, preconditions);
        it is recorded for the decision log and otherwise ignored.
        """
        with self._lock:
            ctx = self.context(action, service, target, incident_id, at)
            decision, reason = authorize(action, ctx)
            if decision == "approval" and approval:
                if hmac.compare_digest(approval, approval_id(incident_id, action, service, target)):
                    decision, reason = "approved", "Approved by on-call."
                else:
                    decision, reason = "deny", "Approval does not match this action."
            record = {"incident_id": incident_id, "action": action, "service": service,
                      "target": target, "at": at, "decision": decision, "reason": reason,
                      "server_context": ctx, "agent_claimed": claimed or {}}
            self.requests.append(record)
            if decision in ("auto", "approved"):
                self.executed.append(record)
            return record
