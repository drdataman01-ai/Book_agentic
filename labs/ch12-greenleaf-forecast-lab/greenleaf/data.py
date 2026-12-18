"""Load Greenleaf's sales, calendar, products and promotions."""
import json
from functools import lru_cache
from pathlib import Path

import numpy as np

LAB = Path(__file__).resolve().parents[1]
DATA = LAB / "data"
QUANTILES = [round(0.1 * k, 1) for k in range(1, 10)]


@lru_cache(maxsize=1)
def load():
    z = np.load(DATA / "sales.npz")
    cal = json.loads((DATA / "calendar.json").read_text())
    products = json.loads((DATA / "products.json").read_text())
    stores = json.loads((DATA / "stores.json").read_text())
    promotions = json.loads((DATA / "promotions.json").read_text())
    S, P, T = z["sales"].shape
    return {
        "sales": z["sales"].reshape(S * P, T).astype(np.float64),     # series x day
        "discount": z["discount"].reshape(S * P, -1),
        "display": z["display"].reshape(S * P, -1),
        "holiday": z["holiday"], "dates": cal["dates"], "history_days": cal["history_days"],
        "products": products, "stores": stores, "promotions": promotions,
        "series": [(s, p["product_id"]) for s in stores for p in products],
        "category": np.array([p["category"] for _ in stores for p in products]),
        "economics": np.array([[p["price"], p["cost"], p["salvage"]] for _ in stores for p in products]),
    }


def critical_ratio(economics: np.ndarray) -> np.ndarray:
    price, cost, salvage = economics.T
    under, over = price - cost, cost - salvage
    return under / (under + over)


def series_index(store: str, product: str) -> int:
    d = load()
    return d["stores"].index(store) * len(d["products"]) + [p["product_id"] for p in d["products"]].index(product)
