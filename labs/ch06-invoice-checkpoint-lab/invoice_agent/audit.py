"""Structured audit records: every route, control result, decision and payment.

Each record is one JSON line. On Cloud Run, set AUDIT_STDOUT=1 and Cloud
Logging captures them; the deployment exports them to a write-once bucket.
On your computer they are appended to AUDIT_FILE (default logs/audit.jsonl),
and shadow_report.py reads them from there.
"""
import json
import os
import threading
import time
from pathlib import Path

AUDIT_FILE = Path(os.environ.get("AUDIT_FILE", Path(__file__).resolve().parents[1] / "logs" / "audit.jsonl"))
_lock = threading.Lock()


def audit(kind: str, ctx=None, **fields) -> dict:
    record = {"time": round(time.time(), 3), "kind": kind}
    if ctx is not None:
        record["message_id"] = ctx.state.get("message", {}).get("message_id")
    record.update(fields)
    line = json.dumps(record, default=str)
    if os.environ.get("AUDIT_STDOUT"):
        print(json.dumps({"severity": "INFO", "message": kind, **record}, default=str), flush=True)
    with _lock:
        AUDIT_FILE.parent.mkdir(parents=True, exist_ok=True)
        with open(AUDIT_FILE, "a") as f:
            f.write(line + "\n")
    return record
