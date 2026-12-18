"""Lab step 5: what happens to the evaluation of months 16-18 if you ignore the label delay.

    python label_delay.py

At the end of November 2026 a fraud is known only if it has been reported.
This script evaluates the same model on months 16-18 twice: with the labels
known on 30 November ("as of today"), and with the eventual labels, which
the synthetic data also holds. Months 13-15, whose labels are complete,
are shown for comparison, with the score distribution month by month --
the drift signal Northgate monitors.
"""
import numpy as np
from sklearn.metrics import average_precision_score

from northgate import store

BUDGET = 0.004          # the review band: the top 0.4% of scores


def evaluate(score, label, amount):
    k = int(len(score) * BUDGET)
    top = np.argsort(-score)[:k]
    caught = label[top].sum()
    return {"fraud_rate": label.mean(), "pr_auc": average_precision_score(label, score) if label.any() else float("nan"),
            "value_caught": amount[top][label[top]].sum() / max(amount[label].sum(), 1e-9),
            "fp_ratio": (k - caught) / max(caught, 1), "fraud_known": int(label.sum())}


def main():
    t, d = store.transactions(), store.decisions()
    rows = np.array([t["index"][int(x)] for x in d["txn_id"]])
    month, fraud, amount, score = t["month"][rows], t["is_fraud"][rows], t["amount"][rows], d["score"].astype(float)
    reported = t["reported_day"][rows]
    today = int(t["day"].max())
    known = fraud & (reported >= 0) & (reported <= today)
    print(f"{'':38s}{'fraud known':>12s}{'fraud rate':>12s}{'PR-AUC':>9s}{'value caught':>14s}{'good per fraud':>16s}")
    for name, mask, labels in [("months 13-15 (labels nearly complete)", (month >= 13) & (month <= 15), fraud),
                               ("months 16-18, labels as of 30 Nov", month >= 16, known),
                               ("months 16-18, eventual labels", month >= 16, fraud)]:
        e = evaluate(score[mask], labels[mask], amount[mask])
        print(f"{name:38s}{e['fraud_known']:12,d}{e['fraud_rate']:12.3%}{e['pr_auc']:9.3f}"
              f"{e['value_caught']:14.1%}{e['fp_ratio']:16.2f}")
    late = fraud & ~known & (month >= 16)
    print(f"\n{late.sum()} frauds in months 16-18 are not yet reported; "
          f"{(late & (np.argsort(np.argsort(-score)) < BUDGET * len(score))).sum()} of them were in the review band.")
    print("\nMonitoring: the score distribution by month (a shift is a reason to recompute thresholds)")
    q99 = np.quantile(score[month <= 15], 0.996)
    for m in range(13, 19):
        s = score[month == m]
        print(f"  month {m}: mean score {s.mean():.5f}, share in today's review band {np.mean(s >= q99):.3%}, "
              f"fraud known {known[month == m].sum():3d} of {fraud[month == m].sum():3d}")


if __name__ == "__main__":
    main()
