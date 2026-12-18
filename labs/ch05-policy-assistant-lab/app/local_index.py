"""A local stand-in for Agent Search, so the lab runs without a cloud account.

It indexes the policy library section by section and ranks sections with
BM25, a standard keyword-ranking formula. It accepts the same filter
expressions as Agent Search, in the form the grounded design writes them:

    country: ANY("UK", "GLOBAL") AND audience: ANY("all") AND grade_band: ANY("all")

Two indexes mirror the two data stores of the lab:
  "grounded"  the current policies in data/manifests/policies.jsonl, with metadata
  "sample"    every file in the bucket (data/manifests/sample_files.txt), as
              unstructured content with no metadata, as the sample imports them
"""
import json
import math
import os
import re
from collections import Counter
from pathlib import Path

DATA = Path(os.environ.get("AF_DATA", Path(__file__).resolve().parents[1] / "data"))
FIELDS = {"country", "audience", "grade_band"}
STOP = set("""a an and are as at be by can do does for from get got how i if in is it
    its may me must my of on or our the their there to was what when where which
    who will with you your am any i'm we also there's""".split())


class FilterError(ValueError):
    """The filter expression could not be parsed. No search is run."""


def words(text: str) -> list[str]:
    """Lower-case content words, crudely stemmed so that 'claims' matches 'claim'."""
    out = []
    for w in re.findall(r"[a-z0-9%$£€]+(?:[.,][0-9]+)?", text.lower()):
        if w in STOP or len(w) < 2:
            continue
        if len(w) > 4 and w.endswith("s"):
            w = w[:-1]
        if len(w) > 5 and w.endswith("ed"):
            w = w[:-2]
        elif len(w) > 6 and w.endswith("ing"):
            w = w[:-3]
        out.append(w[:6])
    return out


def parse_filter(expr: str | None) -> dict[str, set[str]]:
    """Parse 'field: ANY("a", "b") AND ...'. Raise FilterError on anything else."""
    if expr is None:
        return {}
    clauses = [c.strip() for c in expr.split(" AND ")]
    out = {}
    for clause in clauses:
        m = re.fullmatch(r'(\w+): ANY\((.+)\)', clause)
        if not m or m.group(1) not in FIELDS:
            raise FilterError(f"cannot parse filter clause: {clause!r}")
        values = re.findall(r'"([^"]*)"', m.group(2))
        if not values or re.sub(r'"[^"]*"|[\s,]', "", m.group(2)):
            raise FilterError(f"bad value list in clause: {clause!r}")
        out[m.group(1)] = set(values)
    return out


def parse_policy(text: str) -> tuple[str, str, int, str, list[tuple[str, str]]]:
    """Return (doc_id, title, version, effective_from, sections) for one policy file."""
    lines = text.strip().splitlines()
    title = lines[0].strip()
    m = re.match(r"Document (\S+)\. Version (\d+), effective (\S+)\.", lines[1])
    doc_id, version, effective = m.group(1), int(m.group(2)), m.group(3)
    sections = []
    for line in lines[2:]:
        m = re.match(r"(\d+(?:\.\d+)?) (.+)", line.strip())
        if m:
            sections.append((m.group(1), m.group(2)))
    return doc_id, title, version, effective, sections


class LocalIndex:
    def __init__(self, kind: str = "grounded"):
        self.kind = kind
        self._stamp = None
        self._load()

    def _sources(self):
        if self.kind == "grounded":
            manifest = DATA / "manifests" / "policies.jsonl"
            entries = [json.loads(line) for line in manifest.read_text().splitlines() if line]
            return manifest, [(e["content"]["uri"].split("/", 3)[3], e["structData"]) for e in entries]
        listing = DATA / "manifests" / "sample_files.txt"
        return listing, [(rel, {}) for rel in listing.read_text().split()]

    def _load(self):
        source, items = self._sources()
        self._stamp = source.stat().st_mtime_ns
        self.passages, self.meta = [], {}
        for rel, meta in items:
            doc_id, title, version, effective, sections = parse_policy(
                (DATA / "library" / rel).read_text())
            self.meta[doc_id] = meta
            for sec, text in sections:
                self.passages.append({"doc_id": doc_id, "section": sec, "version": version,
                                      "effective_from": effective, "title": title, "text": text})
        self.tokens = [Counter(words(p["title"] + " " + p["text"])) for p in self.passages]
        self.avg = sum(sum(t.values()) for t in self.tokens) / max(len(self.tokens), 1)
        df = Counter(w for t in self.tokens for w in t)
        n = len(self.tokens)
        self.idf = {w: math.log(1 + (n - d + 0.5) / (d + 0.5)) for w, d in df.items()}

    def refresh_if_changed(self):
        source, _ = self._sources()
        if source.stat().st_mtime_ns != self._stamp:
            self._load()

    def _allowed(self, doc_id: str, conditions: dict[str, set[str]]) -> bool:
        if not conditions:
            return True
        meta = self.meta.get(doc_id, {})
        return all(meta.get(field) in values for field, values in conditions.items())

    def search(self, query: str, filter: str | None = None, top_k: int = 5) -> list[dict]:
        conditions = parse_filter(filter)          # raises FilterError: fail closed
        if conditions and self.kind != "grounded":
            raise FilterError("this index has no metadata to filter on")
        self.refresh_if_changed()
        q = words(query)
        k1, b = 1.2, 0.75
        scored = []
        for i, (p, tf) in enumerate(zip(self.passages, self.tokens)):
            if not self._allowed(p["doc_id"], conditions):
                continue
            length = sum(tf.values())
            s = sum(self.idf.get(w, 0) * tf[w] * (k1 + 1) /
                    (tf[w] + k1 * (1 - b + b * length / self.avg)) for w in q if w in tf)
            if s > 0:
                scored.append((-s, i))
        scored.sort()
        return [dict(self.passages[i]) for _, i in scored[:top_k]]


_INDEXES: dict[str, LocalIndex] = {}


def get_index(kind: str) -> LocalIndex:
    if kind not in _INDEXES:
        _INDEXES[kind] = LocalIndex(kind)
    return _INDEXES[kind]
