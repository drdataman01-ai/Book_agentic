"""A stand-in for the licensed news database, behind a query filter.

Before any query leaves, dates of birth, ID and tax numbers are stripped
from it, so applicant identifiers never reach an outside service (Table 11.5).
"""
import re

from .vendors import _watchlist

IDENTIFIERS = re.compile(r"\b(\d{4}-\d{2}-\d{2}|[A-Z]\d{8}|\d{2}-\d{7})\b")


def search(query: str) -> dict:
    clean = IDENTIFIERS.sub("[removed]", query)
    hits = [{"headline": f"{e['name']} named in {e['country']} sanctions designation", "source": "Licensed Wire",
             "date": "2024-05-02"} for e in _watchlist() if e["name"].split()[-1].lower() in clean.lower()]
    return {"query_sent": clean, "articles": hits[:3]}
