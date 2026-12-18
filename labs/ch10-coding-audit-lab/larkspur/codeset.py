"""The code set: the lab's ICD-10-CM extract, searchable as a coder would search it.

The coding standards team publishes the code set; the code-set server
(code_set_server.py) offers it to the agent, and setup_warehouse.py loads
the same file into ref_code_set so that the checks and the auditors use
exactly the version the agent saw.
"""
import csv
import re
from functools import lru_cache
from pathlib import Path

LAB = Path(__file__).resolve().parents[1]
CODE_SET = "icd10cm-fy2027-lab"
FILE = LAB / "data" / "code_set_fy2027.csv"


@lru_cache(maxsize=1)
def codes() -> dict[str, dict]:
    out = {}
    with FILE.open() as f:
        for r in csv.DictReader(f):
            r["billable"] = r["billable"] == "true"
            r["synonyms"] = [s for s in r["synonyms"].split("|") if s]
            r["family"] = r["family"] or None
            out[r["code"]] = r
    return out


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9]+(?:-[a-z0-9]+)*", text.lower())


def search(term: str, limit: int = 5) -> list[dict]:
    """Codes whose description or synonyms match the term, best first.

    An exact synonym scores highest; then a synonym contained in the term;
    then shared words. Ties go to the shorter code, as an index lists a
    category before its subcodes.
    """
    q = " ".join(_tokens(term))
    qt = set(q.split())
    scored = []
    for c in codes().values():
        best = 0
        for s in c["synonyms"] + [c["description"]]:
            st = " ".join(_tokens(s))
            if st == q:
                best = max(best, 100)
            elif f" {st} " in f" {q} ":
                best = max(best, 50 + len(st.split()))
            else:
                best = max(best, len(qt & set(st.split())))
        if best:
            scored.append((-best, len(c["code"]), c["code"]))
    scored.sort()
    return [{"code": code, "description": codes()[code]["description"], "billable": codes()[code]["billable"]}
            for _, _, code in scored[:limit]]


def rows() -> list[dict]:
    """ref_code_set rows."""
    return [{"code_set": CODE_SET, "code": c["code"], "description": c["description"], "billable": c["billable"],
             "severity": c["severity"], "family": c["family"]} for c in codes().values()]
