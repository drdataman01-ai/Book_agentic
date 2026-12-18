"""Lab step 1: generate two years of daily sales for 2,000 store-product series.

    python make_sales.py

Writes data/: sales.npz (sales, discount, display and holiday arrays, store by
product by day), products.json (each product's category and economics),
stores.json, promotions.json (past, scheduled and proposed promotions) and calendar.json.
The same seed always gives the same files.
"""
import json
from datetime import date
from pathlib import Path

import numpy as np

from greenleaf.simulate import HOLIDAY_TYPES, World, make_world

LAB = Path(__file__).resolve().parent
START, DAYS = date(2024, 12, 2), 728 + 14       # two years of history plus two planned weeks


def main():
    w = make_world(World(seed=11, stores=40, products_per_category=10, start=START, days=DAYS))
    out = LAB / "data"
    out.mkdir(exist_ok=True)
    hist = DAYS - 14
    np.savez_compressed(out / "sales.npz", sales=w["sales"][:, :, :hist], discount=w["discount"],
                        display=w["display"], holiday=w["holiday"])
    products = [{k: v for k, v in p.items() if k not in ("base", "elasticity", "season_amp", "season_phase")}
                for p in w["products"]]
    (out / "products.json").write_text(json.dumps(products, indent=1) + "\n")
    (out / "stores.json").write_text(json.dumps(w["stores"]) + "\n")
    last = w["dates"][hist - 1]
    promos = [{**p, "status": "scheduled" if p["start"] > last else "past"} for p in w["promotions"]]
    # ten promotions planners are considering for the next two weeks: not in the data, not in any forecast
    rnd = np.random.default_rng(111)
    scheduled = {p["product_id"] for p in promos if p["status"] == "scheduled"}
    free = [p["product_id"] for p in products if p["product_id"] not in scheduled]
    for k, pid in enumerate(rnd.choice(free, 10, replace=False)):
        start = hist + int(rnd.integers(2, 7))
        promos.append({"promotion_id": f"PROP-{k + 1:03d}", "product_id": str(pid), "start": w["dates"][start],
                       "end": w["dates"][start + 6], "discount": float(rnd.choice([0.15, 0.2, 0.25, 0.3])),
                       "display": bool(rnd.random() < 0.5), "stores": list(range(len(w["stores"]))),
                       "status": "proposed"})
    (out / "promotions.json").write_text(json.dumps(promos, indent=0) + "\n")
    (out / "calendar.json").write_text(json.dumps({"dates": w["dates"], "history_days": hist,
                                                   "holiday_types": HOLIDAY_TYPES}) + "\n")
    s = w["sales"][:, :, :hist]
    print(f"{s.shape[0] * s.shape[1]:,} series x {hist} days ({w['dates'][0]} to {w['dates'][hist - 1]}); "
          f"{s.sum():,} units; {len(w['promotions']):,} promotions, "
          f"{sum(p['status'] == 'scheduled' for p in promos)} scheduled and "
          f"{sum(p['status'] == 'proposed' for p in promos)} proposed for the next two weeks")


if __name__ == "__main__":
    main()
