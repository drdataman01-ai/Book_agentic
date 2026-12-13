"""What the forecast server's tools do (Section 11.5), separate from the MCP plumbing.

get_forecast reads stored results from the nightly batch and never runs a model.
what_if reruns the foundation model for one series with a promotion's discount
and display as covariates. It is the only tool that triggers inference, so the
server counts its calls per night and refuses once the night's budget is spent.
"""
import json
import os
from functools import lru_cache

import numpy as np

from . import store
from .data import QUANTILES, load, series_index

WHAT_IF_BUDGET = int(os.environ.get("WHAT_IF_BUDGET", "25"))     # calls per night
HORIZON = 14


@lru_cache(maxsize=1)
def model():
    from .tsfm import foundation_model
    return foundation_model(os.environ.get("TSFM_BACKEND", "standin"))


def get_forecast(con, store_id: str, product_id: str, horizon_days: int = 7) -> dict:
    """The stored quantile forecast for one store and product, by day."""
    if not 1 <= horizon_days <= HORIZON:
        return {"error": f"horizon_days must be between 1 and {HORIZON}"}
    night, rows = store.read(con, store_id, product_id, horizon_days)
    if not rows:
        return {"error": f"no forecast for {store_id} {product_id}"}
    return {"store": store_id, "product": product_id, "night": night, "model_version": rows[0][2],
            "produced_at": rows[0][3], "quantile_levels": QUANTILES,
            "days": [{"day": day, "quantiles": json.loads(q)} for day, q, _, _ in rows]}


def what_if(con, store_id: str, product_id: str, promotion_id: str) -> dict:
    """Rerun the foundation model for one series with a promotion's covariates; return the changed quantiles.

    Returns {"store", "product", "promotion", "model_version", "calls_used", "budget",
             "days": [{"day", "baseline": [9 quantiles], "with_promotion": [9 quantiles]}],
             "expected_units": {"baseline": median total, "with_promotion": median total}}
    or {"error": reason}. Refuse an unknown or ended promotion, a promotion for another
    product or store, and any call once WHAT_IF_BUDGET calls have been made tonight.
    """
    d = load()
    promo = next((p for p in d["promotions"] if p["promotion_id"] == promotion_id), None)
    if promo is None:
        return {"error": f"unknown promotion {promotion_id}"}
    if promo["status"] == "past":
        return {"error": f"promotion {promotion_id} has ended"}
    if promo["product_id"] != product_id:
        return {"error": f"promotion {promotion_id} is for {promo['product_id']}, not {product_id}"}
    if d["stores"].index(store_id) not in promo["stores"]:
        return {"error": f"promotion {promotion_id} does not include store {store_id}"}
    base = get_forecast(con, store_id, product_id, HORIZON)
    if "error" in base:
        return base
    if not store.count_what_if(con, base["night"], WHAT_IF_BUDGET):
        return {"error": f"tonight's what_if budget of {WHAT_IF_BUDGET} calls is spent"}
    i = series_index(store_id, product_id)
    T = d["history_days"]
    discount, display = d["discount"][i:i + 1].copy(), d["display"][i:i + 1].copy()
    days = [d["dates"].index(x) for x in d["dates"] if promo["start"] <= x <= promo["end"]]
    discount[0, days], display[0, days] = promo["discount"], int(promo["display"])
    q = model().predict(d["sales"][i:i + 1], discount, display, d["holiday"], T, HORIZON)[0]
    baseline = [b["quantiles"] for b in base["days"]]
    if base["model_version"] != model().version:
        # tonight's forecast came from another model: compare like with like
        b = model().predict(d["sales"][i:i + 1], d["discount"][i:i + 1], d["display"][i:i + 1], d["holiday"], T, HORIZON)[0]
        baseline = [[round(float(x), 2) for x in row] for row in b]
    out = [{"day": day["day"], "baseline": baseline[h], "with_promotion": [round(float(x), 2) for x in q[h]]}
           for h, day in enumerate(base["days"])]
    used = con.execute("select n from what_if_calls where night=?", (base["night"],)).fetchone()[0]
    return {"store": store_id, "product": product_id, "promotion": promotion_id, "status": promo["status"],
            "model_version": model().version, "calls_used": used, "budget": WHAT_IF_BUDGET, "days": out,
            "expected_units": {"baseline": round(sum(x["baseline"][4] for x in out), 1),
                               "with_promotion": round(sum(x["with_promotion"][4] for x in out), 1)}}
