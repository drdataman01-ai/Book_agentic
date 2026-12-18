"""Hashes that let anyone holding the tables check that they were not changed.

Each hash is SHA-256 over a canonical form: rows sorted, keys sorted,
numbers written the same way, and no timestamps that a warehouse might
round. So the hash computed when the rows were written can be recomputed
from what the warehouse returns, locally or in BigQuery.
"""
import hashlib
import json
from datetime import date, datetime


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _norm(v):
    if isinstance(v, datetime):
        return v.strftime("%Y-%m-%d %H:%M:%S")    # BigQuery returns UTC-aware values; the lab stores UTC
    if isinstance(v, date):
        return v.isoformat()
    if isinstance(v, float):
        return f"{v:.3f}"
    if v is None:
        return ""
    return v if isinstance(v, (str, int, bool)) else str(v)


def canon(row: dict, fields: list[str]) -> str:
    return json.dumps({f: _norm(row.get(f)) for f in fields}, sort_keys=True, separators=(",", ":"))


PASSAGE_FIELDS = ["passage_id", "doc_id", "doc_type", "author_role", "signed_at", "text"]
ENCOUNTER_FIELDS = ["encounter_id", "facility", "patient_ref", "admit_at", "discharge_at", "payer_class",
                    "discharge_disposition"]
SUGGESTION_FIELDS = ["run_id", "encounter_id", "line_no", "code", "role", "rationale", "confidence",
                     "status", "failures"]


def snapshot_hash(encounter: dict, passages: list[dict]) -> str:
    """One stay's frozen chart: its encounter fields and every passage."""
    body = canon(encounter, ENCOUNTER_FIELDS) + "\n" + "\n".join(
        canon(p, PASSAGE_FIELDS) for p in sorted(passages, key=lambda p: p["passage_id"]))
    return sha256(body)


def batch_hash(snapshot_hashes: list[str]) -> str:
    return sha256("\n".join(sorted(snapshot_hashes)))


def suggestion_hash(row: dict, evidence: list[str]) -> str:
    """One output line and the passages it cites."""
    return sha256(canon(row, SUGGESTION_FIELDS) + "|" + ",".join(sorted(evidence)))


def output_hash(suggestions: list[dict], exceptions: list[dict], tool_calls: list[dict]) -> str:
    """Everything a run wrote, except the manifest that holds this hash."""
    lines = sorted(s["row_sha256"] for s in suggestions)
    lines += sorted(canon(e, ["encounter_id", "reason", "detail"]) for e in exceptions)
    lines += sorted(canon(t, ["encounter_id", "seq", "tool", "arguments", "result"]) for t in tool_calls)
    return sha256("\n".join(lines))


def codes_string(principal: str, secondaries: list[str]) -> str:
    return "|".join([principal] + sorted(secondaries))
