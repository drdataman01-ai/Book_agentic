"""The electronic health record, as Larkspur's EHR team exposes it (read-only).

The chart keeps changing after discharge: physicians sign addenda and late
discharge summaries. `documents(encounter_id, as_of)` returns what was
signed at or before `as_of`, which is how the snapshot job freezes a chart.
"""
import json
from datetime import datetime
from functools import lru_cache
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
FMT = "%Y-%m-%d %H:%M:%S"


@lru_cache(maxsize=1)
def _encounters() -> dict:
    return {e["encounter_id"]: e for e in map(json.loads, (LAB / "data" / "encounters.jsonl").open())}


@lru_cache(maxsize=1)
def _documents() -> dict:
    out = {}
    for d in map(json.loads, (LAB / "data" / "documents.jsonl").open()):
        out.setdefault(d["encounter_id"], []).append(d)
    return out


def discharged(start: str, end: str) -> list[str]:
    """Encounter IDs discharged on dates start..end inclusive (YYYY-MM-DD)."""
    return sorted(e["encounter_id"] for e in _encounters().values() if start <= e["discharge_at"][:10] <= end)


def encounter(encounter_id: str) -> dict | None:
    return _encounters().get(encounter_id)


def documents(encounter_id: str, as_of: str) -> list[dict]:
    """Signed documents at or before as_of ('YYYY-MM-DD HH:MM:SS')."""
    datetime.strptime(as_of, FMT)
    return [d for d in _documents().get(encounter_id, []) if d["signed_at"] <= as_of]
