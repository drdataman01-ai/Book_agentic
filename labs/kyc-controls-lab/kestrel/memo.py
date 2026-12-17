"""Two guardrails on what the file agent writes (Section 11.5).

The completeness check: every required element of the KYC memo must be
present and cite evidence, or the analyst cannot file a decision. The
output filter: no language about suspicion or reporting may appear in
anything an applicant could see.
"""
import re

REQUIRED = ["Identity", "Business purpose", "Ownership", "Screening", "Risk rationale"]
CITE = re.compile(r"\[E:([A-Za-z0-9:_.-]+)\]")
TIPPING_OFF = re.compile(r"suspicio|\bSAR\b|refer(red|ral)? to|financial.intelligence|FinCEN|money laundering", re.I)


def completeness(memo: str, evidence_ids: set[str]) -> list[str]:
    problems = []
    parts = re.split(r"(?m)^(" + "|".join(REQUIRED) + r")\b", memo)
    sections = {parts[i]: parts[i + 1] for i in range(1, len(parts) - 1, 2)}
    for name in REQUIRED:
        body = sections.get(name)
        if body is None:
            problems.append(f"missing section: {name}")
            continue
        cites = set(CITE.findall(body))
        if not cites:
            problems.append(f"{name}: no evidence cited")
        elif cites - evidence_ids:
            problems.append(f"{name}: cites unknown evidence {sorted(cites - evidence_ids)}")
    return problems


def tipping_off(text: str) -> list[str]:
    return [m.group(0) for m in TIPPING_OFF.finditer(text)]
