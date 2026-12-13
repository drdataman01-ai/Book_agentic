"""Train the risk score on three months of past invoices (Lab step 4).

    python train_risk.py

For each past invoice it runs the same controls the workflow runs, turns
the results into the features in invoice_agent/risk.py, and fits a
logistic regression to what the clerks found. The weights go to
invoice_agent/risk_model.json, which the workflow reads.
"""
import json
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score

from invoice_agent.controls import bank_details_changed, find_duplicates, three_way_match
from invoice_agent.risk import FEATURES, MODEL, features
from meridian.erp import get_erp

LAB = Path(__file__).resolve().parent


def history_features():
    erp = get_erp()
    X, y, loss = [], [], []
    for line in (LAB / "meridian/data/history.jsonl").read_text().splitlines():
        inv = json.loads(line)
        po = erp.get_po(inv["po_id"])
        checks = three_way_match(inv, po, erp.get_receipts(inv["po_id"]))
        earlier = [p for p in erp.find_similar(inv["supplier_id"], inv["total"], inv["invoice_date"])
                   if p["invoice_id"] < inv["invoice_id"]]
        checks["duplicates"] = find_duplicates(inv, earlier)
        supplier = erp.supplier(inv["supplier_id"])
        checks["bank_details_changed"] = bank_details_changed(supplier, inv["invoice_date"])
        f = features(inv, checks, erp.supplier_stats(inv["supplier_id"]), supplier)
        X.append([f[k] for k in FEATURES])
        y.append(inv["found_problem"] != "none")
        loss.append(inv["loss"])
    return np.array(X), np.array(y), np.array(loss)


if __name__ == "__main__":
    X, y, loss = history_features()
    split = int(len(y) * 0.8)                      # train on the first ten weeks, test on the rest
    model = LogisticRegression(max_iter=2000, C=1.0).fit(X[:split], y[:split])
    auc = roc_auc_score(y[split:], model.predict_proba(X[split:])[:, 1])
    model = LogisticRegression(max_iter=2000, C=1.0).fit(X, y)
    weights = {"intercept": float(model.intercept_[0]),
               "coef": {k: round(float(c), 4) for k, c in zip(FEATURES, model.coef_[0])},
               "trained_on": f"{len(y):,} invoices, August to October 2026",
               "holdout_auc": round(auc, 3)}
    MODEL.write_text(json.dumps(weights, indent=2) + "\n")
    print(f"{len(y):,} past invoices, {y.sum()} with a problem; hold-out AUC {auc:.3f}")
    for k, c in sorted(weights["coef"].items(), key=lambda kv: -abs(kv[1])):
        print(f"  {k:26s} {c:+.3f}")
    print(f"wrote {MODEL.relative_to(LAB)}")
