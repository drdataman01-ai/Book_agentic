"""What the forecast server's tools do (Section 11.5), separate from the MCP plumbing.

get_forecast reads stored results from the nightly batch and never runs a model.
what_if reruns the foundation model for one series with a promotion's discount
and display as covariates. It is the only tool that triggers inference, so the
server counts its calls per night and refuses once the night's budget is spent.

Lab step 4: what_if is a skeleton; `python use_solution.py` copies in the completed version.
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
    # SKELETON (Lab step 4). In order: look the promotion up in load()["promotions"] and refuse the
    # cases above; read tonight's stored forecast with get_forecast(con, store_id, product_id, HORIZON);
    # count the call with store.count_what_if(con, night, WHAT_IF_BUDGET); copy this series' discount
    # and display rows (series_index), set them to the promotion's values on its days, and run
    # model().predict(...) for this one series from the end of the history (d["history_days"]).
    # If tonight's stored forecast came from another model, rerun this model for the baseline too.
    raise NotImplementedError("Lab step 4: write what_if (see solution/service.py)")