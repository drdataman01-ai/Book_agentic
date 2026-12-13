"""Lab step 1: train the provided gradient-boosted scoring model and test it honestly.

    python train_model.py

Trains on months 1-12 (June 2025 to May 2026) and tests on months 13-15
(June to August 2026), whose labels are complete by the end of November.
It reports decision-tied metrics, not accuracy, and compares the time-based
split with a random split to show how a random split flatters the model.

Then, as the authorization platform would have done, it records for every
transaction in months 13-18 the score, the model version and each feature's
attribution (LightGBM's Shapley values, `pred_contrib=True`). The scoring
MCP server reads these records; it never rescores.
"""
import json
from pathlib import Path

import lightgbm as lgb
import numpy as np
from sklearn.metrics import average_precision_score, roc_auc_score

LAB = Path(__file__).resolve().parent
DATA = LAB / "data"
FEATURES = ["amount_vs_history", "new_device", "merchant_risk", "geo_distance_km", "hour_of_day",
            "txn_velocity_1h", "new_merchant", "card_age_days", "is_international", "log_amount"]
MODEL_VERSION = "fraud-gbm-2026.05"
PARAMS = dict(objective="binary", learning_rate=0.05, num_leaves=15, min_child_samples=200, lambda_l2=5.0,
              feature_fraction=0.9, bagging_fraction=0.8, bagging_freq=1, seed=8, verbose=-1,
              num_threads=2, deterministic=True, force_row_wise=True)
ROUNDS = 200


def load():
    t = np.load(DATA / "transactions.npz")
    return {k: t[k] for k in t.files}


def matrix(t, mask):
    return np.column_stack([t[f][mask].astype(np.float32) for f in FEATURES])


def value_caught(score, fraud, amount, budget_share=0.004):
    """Share of fraud value among the top `budget_share` of transactions by score."""
    k = max(1, int(len(score) * budget_share))
    top = np.argsort(-score)[:k]
    return amount[top][fraud[top]].sum() / amount[fraud].sum(), int(fraud[top].sum()), k - int(fraud[top].sum())


def report(name, score, fraud, amount):
    share, caught, fp = value_caught(score, fraud, amount)
    print(f"  {name:34s} AUC {roc_auc_score(fraud, score):.3f}  PR-AUC {average_precision_score(fraud, score):.3f}"
          f"  fraud value in top 0.4%: {share:.1%}  ({caught} fraud, {fp} good per {caught + fp} flagged)")
    return {"auc": roc_auc_score(fraud, score), "pr_auc": average_precision_score(fraud, score),
            "value_caught_top_0_4pct": share, "false_positive_ratio": fp / max(caught, 1)}


def main():
    t = load()
    train, test = t["month"] <= 12, (t["month"] >= 13) & (t["month"] <= 15)
    model = lgb.train(PARAMS, lgb.Dataset(matrix(t, train), t["is_fraud"][train].astype(int),
                                          feature_name=FEATURES), ROUNDS)
    print(f"trained {MODEL_VERSION} on months 1-12: {train.sum():,} transactions, "
          f"{t['is_fraud'][train].sum():,} fraud")
    print("Test on months 13-15 (a later period; by 30 November its labels are nearly complete):")
    s_test = model.predict(matrix(t, test))
    acc = ((s_test >= 0.5) == t["is_fraud"][test]).mean()
    print(f"  accuracy at 0.5 is {acc:.2%} -- and says nothing; "
          f"'never fraud' scores {1 - t['is_fraud'][test].mean():.2%}")
    metrics = {"time_split": report("time-based split", s_test, t["is_fraud"][test], t["amount"][test])}

    rng = np.random.default_rng(1)                   # the mistake: a random split of months 1-15
    pool = np.flatnonzero(t["month"] <= 15)
    rng.shuffle(pool)
    pool = pool[: len(pool) // 2]                    # half the data is enough to make the point
    cut = int(len(pool) * 0.8)
    a, b = np.zeros(len(t["month"]), bool), np.zeros(len(t["month"]), bool)
    a[pool[:cut]], b[pool[cut:]] = True, True
    random_model = lgb.train(PARAMS, lgb.Dataset(matrix(t, a), t["is_fraud"][a].astype(int),
                                                 feature_name=FEATURES), ROUNDS)
    metrics["random_split"] = report("random split (leaks the future)", random_model.predict(matrix(t, b)),
                                     t["is_fraud"][b], t["amount"][b])
    model.save_model(str(DATA / "model.txt"))

    # What the authorization platform recorded for months 13-18: every score, and the
    # attributions for the top 3% of scores, which is where the review band lies.
    scored = t["month"] >= 13
    score = model.predict(matrix(t, scored))
    band = score >= np.quantile(score, 0.97)
    ids = t["txn_id"][scored]
    contrib = model.predict(matrix(t, scored)[band], pred_contrib=True)[:, :-1]   # drop the bias column
    np.savez_compressed(DATA / "decisions.npz", txn_id=ids, score=score.astype(np.float32),
                        explained_txn_id=ids[band], contrib=contrib.astype(np.float32))
    # A library of past cases for similar_cases: months 1-12, scored the same way.
    lib = train & (t["is_fraud"] | (np.random.default_rng(2).random(len(train)) < 0.004))
    np.savez_compressed(DATA / "case_library.npz", txn_id=t["txn_id"][lib], is_fraud=t["is_fraud"][lib],
                        day=t["day"][lib], amount=t["amount"][lib],
                        contrib=model.predict(matrix(t, lib), pred_contrib=True)[:, :-1].astype(np.float32))
    (DATA / "model_card.json").write_text(json.dumps({
        "model_version": MODEL_VERSION, "features": FEATURES, "trained_on": "months 1-12 (2025-06 to 2026-05)",
        "tested_on": "months 13-15 (2026-06 to 2026-08)", "attributions": "LightGBM pred_contrib (TreeSHAP)",
        "params": PARAMS, "rounds": ROUNDS, "metrics": metrics}, indent=2) + "\n")
    print(f"recorded score and attributions for {scored.sum():,} transactions in months 13-18; "
          f"case library of {lib.sum():,} past cases")


if __name__ == "__main__":
    main()
