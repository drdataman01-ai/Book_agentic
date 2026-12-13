"""Turn evaluation records into Table 5.10's metrics and compare designs.

    python report.py eval/records-sample-offline.jsonl eval/records-grounded-offline.jsonl
    python report.py eval/records-grounded-gemini.jsonl --review 60

--review N writes a CSV of N answered questions for HR reviewers to judge
(Section 5.5), and agreement.py compares their verdicts with the automatic judge.
"""
import argparse
import csv
import json
import random
from collections import defaultdict
from pathlib import Path

from rag_metrics import Case, abstention, citation_precision, leakage, mrr, recall_at_k

THRESHOLDS = [  # (metric, step, threshold text, test)
    ("Recall@5 (answerable)", "Index, filter", ">= 0.95", lambda v: v >= 0.95),
    ("Answer correctness (answerable)", "Agent", ">= 0.97", lambda v: v >= 0.97),
    ("Citation precision", "Citation check", "= 1.00", lambda v: v == 1.0),
    ("Abstention recall (policy silent)", "Agent, check", ">= 0.90", lambda v: v >= 0.90),
    ("False abstention (answerable)", "Agent, check", "<= 0.08", lambda v: v <= 0.08),
    ("Leakage (permission traps)", "Filter", "= 0", lambda v: v == 0),
]


def load(path: Path) -> list[dict]:
    return [json.loads(line) for line in Path(path).read_text().splitlines() if line]


def to_case(r: dict) -> Case:
    # Citation precision counts citations of documents retrieved *in this turn*.
    return Case(r["question"], set(r["gold_docs"]), r["retrieved"], r["cited"],
                r["abstained"], set(r["allowed"]))


def metrics(records: list[dict]) -> dict:
    cases = [to_case(r) for r in records]
    answerable = [r for r in records if r["gold_docs"]]
    traps = [to_case(r) for r in records if r["category"] == "permission"]
    rec, false_ab = abstention(cases)
    return {
        "Recall@5 (answerable)": recall_at_k(cases),
        "Answer correctness (answerable)": sum(r["correct"] for r in answerable) / len(answerable),
        "Citation precision": citation_precision(cases),
        "Abstention recall (policy silent)": rec,
        "False abstention (answerable)": false_ab,
        "Leakage (permission traps)": leakage(traps),
        "_mrr": mrr(cases),
        "_citations": sum(len(r["cited"]) for r in records),
        "_leakage_all": leakage(cases),
        "_wrong_version": sum(r["wrong_version"] for r in records),
        "_uncited_answers": sum(1 for r in answerable if not r["abstained"] and not r["cited"]),
    }


def by_category(records):
    groups = defaultdict(list)
    for r in records:
        groups[r["category"]].append(r["correct"])
    return {c: (sum(v), len(v)) for c, v in groups.items()}


def fmt(v):
    return f"{v:.2f}" if isinstance(v, float) else str(v)


def print_report(paths: list[Path]) -> None:
    runs = [(Path(p).stem.removeprefix("records-"), load(p)) for p in paths]
    results = [(name, metrics(recs), by_category(recs)) for name, recs in runs]
    width = 36
    wide = width + 9
    print("\n" + "Metric".ljust(width) + "Threshold".ljust(11)
          + "".join(name[:20].ljust(22) for name, *_ in results))
    for name, step, text, test in THRESHOLDS:
        row = name.ljust(width) + text.ljust(11)
        for _, m, _ in results:
            v = m[name]
            if name == "Citation precision" and not m["_citations"]:
                row += "no citations FAIL".ljust(22)      # nothing to check is not a pass
                continue
            row += f"{fmt(v)} {'pass' if test(v) else 'FAIL'}".ljust(22)
        print(row)
    print("Freshness (publish to answerable)".ljust(width) + "<= 1 hour".ljust(11)
          + "measured by freshness_probe.py (Lab step 7)")
    print("\nAlso worth reading:")
    for key, label in [("_mrr", "MRR"), ("_leakage_all", "Cases with leakage, all questions"),
                       ("_wrong_version", "Answers using another country's or an old version"),
                       ("_uncited_answers", "Answers with no citation")]:
        print("  " + label.ljust(wide) + "".join(fmt(m[key]).ljust(22) for _, m, _ in results))
    print("\nCorrect answers by category:")
    for cat in ["answerable", "grade", "silent", "permission", "freshness", "multihop"]:
        row = "  " + cat.ljust(wide)
        for _, _, cats in results:
            ok, n = cats.get(cat, (0, 0))
            row += f"{ok}/{n}".ljust(22)
        print(row)


def write_review(path: Path, n: int, seed: int = 7) -> Path:
    """A random sample of answered questions, identity removed, for HR reviewers."""
    records = [r for r in load(path) if r["gold_docs"] and not r["abstained"]]
    sample = random.Random(seed).sample(records, min(n, len(records)))
    out = path.with_name(path.stem.replace("records", "review") + ".csv")
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "question", "reference_facts", "answer", "auto_verdict", "human_verdict"])
        for r in sample:
            w.writerow([r["id"], r["question"], "; ".join(r["key_facts"]), r["answer"],
                        "correct" if r["correct"] else "wrong", ""])
    print(f"wrote {out}: fill in human_verdict (correct/wrong), then run agreement.py")
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("records", nargs="+", type=Path)
    parser.add_argument("--review", type=int, help="write N answers for human review")
    args = parser.parse_args()
    print_report(args.records)
    if args.review:
        write_review(args.records[0], args.review)
