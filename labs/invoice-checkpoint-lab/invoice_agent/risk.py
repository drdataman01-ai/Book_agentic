"""The risk score: control results plus a small model trained on past exceptions.

train_risk.py fits a logistic regression on three months of history and
writes its weights to risk_model.json. The score is the model's estimated
probability that the invoice has a problem that would cost money.
"""
import json
import math
from pathlib import Path

MODEL = Path(__file__).resolve().parent / "risk_model.json"
FEATURES = ["price_variance", "price_over_tolerance", "qty_over", "receipt_missing",
            "duplicate", "bank_changed", "log_amount", "supplier_problem_rate",
            "supplier_exception_rate", "produce", "new_supplier"]


def features(invoice: dict, checks: dict, stats: dict, supplier: dict) -> dict:
    n = stats.get("invoices", 0)
    return {
        "price_variance": max(checks["price_variance_max"], 0.0),
        "price_over_tolerance": float(checks["price_variance_max"] > 0.01),
        "qty_over": float(checks["qty_over"]),
        "receipt_missing": float(checks["receipt_missing"]),
        "duplicate": float(bool(checks["duplicates"])),
        "bank_changed": float(checks["bank_details_changed"]),
        "log_amount": math.log10(max(invoice["total"], 1.0)),
        "supplier_problem_rate": (stats.get("problems", 0) + 0.5) / (n + 20),
        "supplier_exception_rate": (stats.get("exceptions", 0) + 2) / (n + 10),
        "produce": float(supplier.get("category") == "produce"),
        "new_supplier": float(n < 3),
    }


_weights: dict | None = None


def score(f: dict) -> float:
    global _weights
    if _weights is None:
        _weights = json.loads(MODEL.read_text())
    z = _weights["intercept"] + sum(_weights["coef"][k] * f[k] for k in FEATURES)
    return round(1 / (1 + math.exp(-z)), 4)
