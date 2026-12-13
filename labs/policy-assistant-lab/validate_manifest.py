"""Metadata lint: publishing is blocked until a policy's metadata validates.

This is the change that came out of the failure walk-through (Table 5.8,
second row): a German policy tagged country = GLOBAL would be shown to
everyone, so metadata is checked before anything is published.

    python validate_manifest.py                      # the whole manifest
    python validate_manifest.py data/updates/annual-leave-v8.json
"""
import json
import re
import sys
from pathlib import Path

LAB = Path(__file__).resolve().parent
COUNTRIES = {"UK", "US", "DE", "GLOBAL"}
REQUIRED = {"title", "country", "audience", "grade_band", "version", "effective_from", "owner"}
ID = re.compile(r"^(UK|US|DE|GLOBAL)-[A-Z]+-v(\d+)$")
MANAGER_WORDS = ("managers only", "disciplinary", "calibration", "salary review", "redundancy")


def problems(entry: dict, text: str | None = None) -> list[str]:
    """Everything wrong with one manifest entry (and, if given, its document text)."""
    out, meta, doc_id = [], entry.get("structData", {}), entry.get("id", "")
    m = ID.match(doc_id)
    if not m:
        out.append(f"id {doc_id!r} must look like UK-LEAVE-v7")
    if missing := REQUIRED - meta.keys():
        out.append(f"missing fields: {sorted(missing)}")
    if meta.get("country") not in COUNTRIES:
        out.append(f"country must be one of {sorted(COUNTRIES)}")
    if meta.get("audience") not in {"all", "managers"}:
        out.append("audience must be all or managers")
    if meta.get("grade_band") not in {"all", "g7plus"}:
        out.append("grade_band must be all or g7plus")
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(meta.get("effective_from", ""))):
        out.append("effective_from must be a date, YYYY-MM-DD")
    if m and meta.get("country") and m.group(1) != meta["country"]:
        out.append(f"id says {m.group(1)} but country says {meta['country']}")
    if m and meta.get("version") != int(m.group(2)):
        out.append("version does not match the id")
    title = meta.get("title", "").lower()
    if any(w in title for w in MANAGER_WORDS) and meta.get("audience") != "managers":
        out.append("title suggests a manager-only document but audience is not managers")
    if text is not None:
        if f"Document {doc_id}." not in text:
            out.append("the document text does not carry this id")
        for country, name in {"UK": "United Kingdom", "US": "United States", "DE": "Germany"}.items():
            if name.lower() in text.splitlines()[0].lower() and meta.get("country") != country:
                out.append(f"the title names {name} but country is {meta.get('country')}")
    return out


def main(paths: list[str]) -> int:
    if paths:
        entries = [(json.loads(Path(p).read_text()), Path(p).with_suffix(".txt")) for p in paths]
    else:
        entries = []
        for line in (LAB / "data/manifests/policies.jsonl").read_text().splitlines():
            e = json.loads(line)
            entries.append((e, LAB / "data/library" / e["content"]["uri"].split("/", 3)[3]))
    bad = 0
    for entry, path in entries:
        found = problems(entry, path.read_text() if path.exists() else None)
        if found:
            bad += 1
            print(f"BLOCKED {entry.get('id')}: " + "; ".join(found))
    print(f"{len(entries) - bad} of {len(entries)} entries valid")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
