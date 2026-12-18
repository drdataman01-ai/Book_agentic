"""Lab step 4: recompute Listing 8.1's thresholds with your model's test-period scores.

    python fraud_policy.py          # the book's version, with a simulated score
    python policy_with_model.py     # the same search, with the scores your model gave months 13-15

The costs, review minutes and analyst capacity are Listing 8.1's. The test
period has 270,000 transactions where Northgate sees 600,000 a day, so
capacity is scaled to the same share of volume, and every result is
reported per Northgate day.
"""
import numpy as np

from northgate import store

LOSS_SHARE, CHARGEBACK_OPS, DECLINE_FRICTION, REVIEW_MIN_COST = 1.0, 25.0, 6.0, 0.70
CAPACITY_PER_DAY, NORTHGATE_PER_DAY = 14 * 7.5 * 60, 600_000


def load_test_period():
    t, d = store.transactions(), store.decisions()
    rows = np.array([t["index"][int(x)] for x in d["txn_id"]])
    keep = (t["month"][rows] >= 13) & (t["month"][rows] <= 15)
    return d["score"][keep].astype(float), t["is_fraud"][rows][keep], t["amount"][rows][keep]


def period_cost(score, fraud, amount, t_review, t_block, minutes, capacity):
    block = score >= t_block
    review = (score >= t_review) & ~block
    order = np.argsort(-score[review])
    can_review = min(int(review.sum()), int(capacity // minutes))
    reviewed = np.zeros(len(score), bool)
    reviewed[np.flatnonzero(review)[order][:can_review]] = True
    caught = (block | reviewed) & fraud
    missed = fraud & ~caught
    false_blocks = block & ~fraud
    cost = ((missed * (amount * LOSS_SHARE + CHARGEBACK_OPS)).sum() + false_blocks.sum() * DECLINE_FRICTION
            + can_review * minutes * REVIEW_MIN_COST)
    return cost, can_review, int(caught.sum()), int(false_blocks.sum())


def main():
    score, fraud, amount = load_test_period()
    scale = NORTHGATE_PER_DAY / len(score)          # results per Northgate day
    capacity = CAPACITY_PER_DAY / scale
    grid = np.unique(np.quantile(score, np.concatenate([np.linspace(0.97, 0.999, 30),
                                                        np.linspace(0.999, 0.99995, 30)])))
    print(f"test period: {len(score):,} transactions, {fraud.sum()} fraud, "
          f"${amount[fraud].sum():,.0f} fraud value; results per Northgate day (x{scale:.2f})")
    for label, minutes in [("analyst alone (6 min/alert)", 6.0), ("with case summary (3.5 min/alert)", 3.5)]:
        best = min((period_cost(score, fraud, amount, tr, tb, minutes, capacity)[0], tr, tb)
                   for tr in grid for tb in grid if tb > tr)
        cost, rev, caught, fb = period_cost(score, fraud, amount, best[1], best[2], minutes, capacity)
        print(f"{label:34s} review>={best[1]:.4f} block>={best[2]:.4f}  reviewed/day {rev * scale:6,.0f}  "
              f"caught {caught}/{fraud.sum()}  false blocks/day {fb * scale:5,.0f}  cost ${cost * scale:,.0f}/day")
    block_only = min((period_cost(score, fraud, amount, 2.0, tb, 6.0, 0)[0], tb) for tb in grid)
    print(f"{'no review: best block threshold':34s} block>={block_only[1]:.4f}  cost ${block_only[0] * scale:,.0f}/day")


if __name__ == "__main__":
    main()
