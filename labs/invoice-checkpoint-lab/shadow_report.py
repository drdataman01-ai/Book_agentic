"""Compute Table 6.5 and Table 6.7's metrics from the workflow's own logs (Lab step 4).

    python shadow_report.py                       # logs/shadow-audit.jsonl
    python shadow_report.py logs/cloud-audit.jsonl

It joins the audit log's route records with the answer key
(meridian/data/truth.jsonl), which the workflow never saw. Because the log
records each invoice's risk score and control results, not just its route,
it can replay any review threshold on the same month, and it recommends the
one with the lowest total cost.
"""
import json
import sys
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parent
REVIEW_COST = 6.00      # 8 minutes of a clerk at $0.75/min, plus tooling (Listing 6.2)
CATCH = 0.95            # reviewers catch 95% of the problems they look at
REVIEW_BUDGET = 0.08    # at most 8% of invoices in front of a clerk (treasury is separate)


def load(audit_path: Path):
    truth = {t["message_id"]: t for t in map(json.loads, (LAB / "meridian/data/truth.jsonl").open())}
    routes, validated, evidence = {}, {}, {}
    for r in map(json.loads, audit_path.open()):
        if r["kind"] == "route":
            routes[r["message_id"]] = r
        elif r["kind"] == "validated":
            validated[r["message_id"]] = r
        elif r["kind"] == "evidence":
            evidence[r["message_id"]] = r
    ids = [m for m in truth if m in validated]
    return truth, routes, validated, evidence, ids


def policy_cost(review, loss):
    missed = loss * np.where(review, 1 - CATCH, 1.0)
    return review.sum() * REVIEW_COST, missed.sum()


def main(audit_path: Path):
    truth, routes, validated, evidence, ids = load(audit_path)
    n = len(ids)
    loss = np.array([truth[m]["loss"] for m in ids])
    amount = np.array([truth[m]["total"] for m in ids])
    routed = [routes.get(m) for m in ids]
    invalid = np.array([r is None for r in routed])            # failed validation -> clerk
    risk = np.array([r["risk"] if r else 1.0 for r in routed])
    clean = np.array([bool(r and r["clean_match"]) for r in routed])
    bank = np.array([bool(r and r["bank_changed"]) for r in routed])
    used = routed[0]["threshold"] if routed and routed[0] else None

    def design(t):           # the risk-routed design's own rule, replayed at threshold t
        return invalid | bank | ~clean | (risk >= t)

    print(f"{n:,} invoices; {int((loss > 0).sum())} with a problem; exposure ${loss.sum():,.0f}")
    print(f"\nReview policies on this month (Table 6.5 from your run)")
    print(f"{'Policy':34s}{'Reviewed':>9s}{'Labor':>11s}{'Missed loss':>13s}{'Total':>11s}")
    grid = np.unique(np.round(risk, 3))
    best_design = min(grid, key=lambda t: sum(policy_cost(design(t), loss)))
    rows = [("Review none", np.zeros(n, bool)), ("Review all", np.ones(n, bool)),
            ("Amount >= $5,000", amount >= 5_000), ("Amount >= $1,000", amount >= 1_000),
            (f"Risk-routed, threshold {used}", design(used)),
            (f"Risk-routed, threshold {best_design:.3f}", design(best_design))]
    for label, mask in rows:
        labor, missed = policy_cost(mask, loss)
        print(f"{label:34s}{mask.sum():9,d}{labor:11,.0f}{missed:13,.0f}{labor + missed:11,.0f}")
    best = design(best_design)
    print(f"\nRecommended REVIEW_THRESHOLD={best_design:.3f}: clerks review {(best & ~bank).mean():.1%} "
          f"of invoices and treasury {bank.mean():.1%}. The design's rule also sends every failed "
          f"match and invalid extraction to a clerk, whatever the score.")

    # Table 6.7: the thresholds the shadow run can measure.
    pdf = [m for m in ids if truth[m]["channel"] == "pdf"]
    right = sum(abs(validated[m]["extracted_total"] - truth[m]["total"]) < 0.005 and
                validated[m]["supplier_id"] == truth[m]["supplier_id"] for m in pdf)
    leaked = sum(1 for m in ids if routes.get(m) and
                 abs(routes[m]["total"] - truth[m]["total"]) >= 0.005)
    dups = [m for m in ids if truth[m]["problem"] == "duplicate"]
    dup_hit = sum(bool(routes.get(m) and routes[m]["duplicates"]) or m not in routes for m in dups)
    review = design(used)
    clerk_share = (review & ~bank).mean()
    value_share = loss[review].sum() / loss.sum() if loss.sum() else 1.0
    banks = [m for m in ids if truth[m]["bank_change"] != "none"]
    bank_hit = sum(bool(routes.get(m) and routes[m]["route"] == "TREASURY") for m in banks)
    cited = [f for e in evidence.values() for f in e["findings"]]
    supported = sum(bool(f.get("supported")) for f in cited)
    print("\nEvaluation thresholds (Table 6.7) measured in shadow mode")
    for label, value, target, ok in [
        ("Total and supplier extracted correctly (PDFs)", f"{right / len(pdf):.2%}", ">= 99.5%",
         right / len(pdf) >= 0.995),
        ("Invalid extraction reaching the controls", str(leaked), "0", leaked == 0),
        ("Seeded duplicates detected", f"{dup_hit}/{len(dups)}", "100%", dup_hit == len(dups)),
        ("Share of problem value routed to review", f"{value_share:.1%} (clerks see {clerk_share:.1%})",
         ">= 90%", value_share >= 0.9 and clerk_share <= REVIEW_BUDGET),
        ("Bank-detail changes routed to treasury", f"{bank_hit}/{len(banks)}", "100%", bank_hit == len(banks)),
        ("Evidence-pack claims supported by cited lines",
         f"{supported}/{len(cited)}" if cited else "no evidence packs logged", ">= 98%",
         bool(cited) and supported / len(cited) >= 0.98),
        ("Approvals outside authority or by the requester", "see attack_test.py", "0", None),
        ("Canary catch rate, per reviewer", "needs real reviewers (pilot)", ">= 95%", None),
    ]:
        mark = "" if ok is None else ("pass" if ok else "FAIL")
        print(f"  {label:48s}{value:>30s}  {target:>9s}  {mark}")
    missed_ids = [m for m, r, l in zip(ids, review, loss) if l > 0 and not r]
    print(f"\nProblems the design would have paid without a person: {len(missed_ids)}, "
          f"${loss[~review].sum():,.0f}")
    for m in missed_ids[:8]:
        t, r = truth[m], routes[m]
        print(f"  {m} {t['problem']:10s} ${t['loss']:>9,.2f} of ${t['total']:>10,.2f}  risk {r['risk']:.3f}")


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else LAB / "logs" / "shadow-audit.jsonl")
