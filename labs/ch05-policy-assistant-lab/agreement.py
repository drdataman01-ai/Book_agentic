"""How often does the automatic judge agree with HR reviewers? (Section 5.7)

    python report.py eval/records-grounded-gemini.jsonl --review 60
    # HR reviewers fill in human_verdict (correct or wrong) in the CSV, then:
    python agreement.py eval/review-grounded-gemini.csv

The automatic judge may be used for routine regression runs only if it
agrees with the reviewers on at least 90% of the 60 answers.
"""
import csv
import sys

rows = [r for r in csv.DictReader(open(sys.argv[1])) if r["human_verdict"].strip()]
if not rows:
    sys.exit("No human verdicts yet: fill in the human_verdict column first.")
agree = sum(r["auto_verdict"] == r["human_verdict"].strip().lower() for r in rows)
share = agree / len(rows)
print(f"{agree} of {len(rows)} verdicts agree ({share:.0%}).")
for r in rows:
    if r["auto_verdict"] != r["human_verdict"].strip().lower():
        print(f"  {r['id']}: judge says {r['auto_verdict']}, reviewer says {r['human_verdict']}"
              f" -- {r['question']}")
print("The judge may be used for regression runs." if share >= 0.9 else
      "Below 90%: keep human review, and improve the reference facts or the judge.")
