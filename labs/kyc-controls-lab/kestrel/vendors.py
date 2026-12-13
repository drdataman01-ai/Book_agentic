"""The two vendors' logic, behind identity_vendor_server.py and sanctions_vendor_server.py.

Identity verification checks a person against the vendor's registry.
Sanctions screening compares a name with the watchlist; a close name is a
*possible* match, with a score and whether the date of birth also matches.
Only a person may clear a possible match.
"""
import json
import re
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parents[1] / "data"


@lru_cache(maxsize=1)
def _identities():
    return json.loads((DATA / "identities.json").read_text())


@lru_cache(maxsize=1)
def _watchlist():
    return json.loads((DATA / "watchlist.json").read_text())


def _norm(name: str) -> str:
    return re.sub(r"\b[A-Z]\.\s*", "", name).lower().replace("-", " ").strip()


def verify_identity(name: str, dob: str, id_number: str) -> dict:
    rec = _identities().get(id_number)
    ok = bool(rec) and _norm(rec["name"]) == _norm(name) and rec["dob"] == dob
    return {"status": "verified" if ok else "failed", "reference": f"IDV-{id_number[-6:]}",
            "liveness": "passed" if ok else "not_run", "reason": None if ok else "no matching record"}


def screen_sanctions(name: str, dob: str = "") -> dict:
    hits = []
    for e in _watchlist():
        score = SequenceMatcher(None, _norm(name), _norm(e["name"])).ratio()
        if score >= 0.82:
            hits.append({"entry_id": e["entry_id"], "listed_name": e["name"], "score": round(score, 3),
                         "dob_match": bool(dob) and dob == e["dob"], "listed_country": e["country"]})
    return {"hits": sorted(hits, key=lambda h: -h["score"])}


def match_details(entry_id: str) -> dict:
    e = next((w for w in _watchlist() if w["entry_id"] == entry_id), None)
    return {"entry": e, "programme": "synthetic sanctions programme", "aliases": []} if e else {"error": "NOT_FOUND"}
