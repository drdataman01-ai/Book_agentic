"""Synthetic daily sales for grocery store-product series, with promotions and holidays.

One generator makes two datasets with different parameters:
  - Greenleaf's 2,000 series (40 stores x 50 fresh products), for the backtest;
  - another retailers' corpus, used only to pretrain the offline stand-in for the
    foundation model, so that the stand-in forecasts Greenleaf zero-shot, as a
    real foundation model would.
Sales are demand: the lab assumes no stockouts in history.
"""
from dataclasses import dataclass, field
from datetime import date, timedelta

import numpy as np

CATEGORIES = ["produce", "bakery", "meat", "deli", "prepared"]
# Holiday types are covariates every forecaster could know in advance.
HOLIDAY_TYPES = {0: "none", 1: "closed_or_quiet", 2: "feast_eve", 3: "feast_prep", 4: "cookout", 5: "game_day"}


def us_holidays(start: date, days: int) -> np.ndarray:
    """Holiday type for each day of the calendar."""
    out = np.zeros(days, np.int8)
    def mark(d, kind):
        i = (d - start).days
        if 0 <= i < days:
            out[i] = kind
    for y in range(start.year, start.year + days // 365 + 2):
        nov1 = date(y, 11, 1)
        thanks = nov1 + timedelta(days=(3 - nov1.weekday()) % 7 + 21)
        mark(thanks, 1)
        mark(thanks - timedelta(1), 3)
        mark(thanks - timedelta(2), 3)
        mark(date(y, 12, 24), 2)
        mark(date(y, 12, 25), 1)
        mark(date(y, 12, 31), 2)
        mark(date(y, 1, 1), 1)
        mark(date(y, 7, 4), 4)
        mark(date(y, 7, 3), 4)
        may31 = date(y, 5, 31)
        mark(may31 - timedelta(days=may31.weekday()), 4)                   # Memorial Day
        sep1 = date(y, 9, 1)
        mark(sep1 + timedelta(days=(0 - sep1.weekday()) % 7), 4)            # Labor Day
        feb1 = date(y, 2, 1)
        mark(feb1 + timedelta(days=(6 - feb1.weekday()) % 7 + 7), 5)        # Super Bowl Sunday
        a = y % 19; b, c = divmod(y, 100); d, e = divmod(b, 4); g = (8 * b + 13) // 25
        h = (19 * a + b - d - g + 15) % 30; j, k = divmod(c, 4); m = (a + 11 * h) // 319
        r = (2 * e + 2 * j - k - h + m + 32) % 7
        n = (h - m + r + 90) // 25; p = (h - m + r + n + 19) % 32
        easter = date(y, n, p)
        mark(easter - timedelta(1), 3)
    return out


@dataclass
class World:
    seed: int
    stores: int
    products_per_category: int
    start: date
    days: int
    base_mean: float = 18.0
    dispersion: float = 8.0
    promos_per_year: float = 6.0
    holiday_effect: dict = field(default_factory=lambda: {
        # category -> multiplier per holiday type 1..5
        "produce": [0.35, 1.35, 1.9, 1.25, 1.05], "bakery": [0.30, 1.7, 1.8, 1.15, 1.1],
        "meat": [0.30, 1.4, 2.1, 1.9, 1.3], "deli": [0.40, 1.5, 1.4, 1.3, 1.8],
        "prepared": [0.50, 1.6, 1.2, 1.2, 1.6]})
    dow_effect: dict = field(default_factory=lambda: {
        "produce": [0.9, 0.85, 0.9, 0.95, 1.1, 1.3, 1.0], "bakery": [0.85, 0.8, 0.85, 0.9, 1.1, 1.35, 1.15],
        "meat": [0.8, 0.8, 0.85, 0.95, 1.2, 1.35, 1.05], "deli": [1.0, 1.0, 1.0, 1.05, 1.1, 1.0, 0.85],
        "prepared": [1.05, 1.05, 1.05, 1.1, 1.15, 0.85, 0.75]})


def make_world(w: World) -> dict:
    rnd = np.random.default_rng(w.seed)
    cal = [w.start + timedelta(days=i) for i in range(w.days)]
    dow = np.array([d.weekday() for d in cal])
    doy = np.array([d.timetuple().tm_yday for d in cal])
    hol = us_holidays(w.start, w.days)
    products = []
    for cat in CATEGORIES:
        for k in range(w.products_per_category):
            price = round(float(rnd.uniform(1.5, 8.0)), 2)
            cost = round(price * float(rnd.uniform(0.40, 0.65)), 2)
            salvage = round(cost * float(rnd.choice([0.0, 0.15, 0.3, 0.45])), 2)
            products.append({"product_id": f"P{len(products) + 1:03d}", "category": cat,
                             "name": f"{cat} item {k + 1}", "price": price, "cost": cost, "salvage": salvage,
                             "shelf_life_days": int(rnd.integers(1, 4)),
                             "base": float(rnd.gamma(2.0, w.base_mean / 2.0)) + 1.0,
                             "elasticity": float(rnd.uniform(2.0, 5.0)),
                             "season_amp": float(rnd.uniform(0.05, 0.25)), "season_phase": int(rnd.integers(0, 365))})
    store_scale = rnd.lognormal(0.0, 0.3, w.stores)
    n_p = len(products)
    # promotions: chain-wide or for half the stores, about promos_per_year a year per product
    promos, discount, display = [], np.zeros((w.stores, n_p, w.days)), np.zeros((w.stores, n_p, w.days))
    for j, p in enumerate(products):
        t = int(rnd.integers(0, 60))
        while t < w.days:
            length = int(rnd.choice([3, 4, 7, 7, 7]))
            disc = float(rnd.choice([0.1, 0.15, 0.2, 0.25, 0.3]))
            disp = bool(rnd.random() < 0.4)
            stores = list(range(w.stores)) if rnd.random() < 0.7 else sorted(rnd.choice(w.stores, w.stores // 2, replace=False).tolist())
            end = min(t + length, w.days)
            discount[stores, j, t:end] = disc
            display[stores, j, t:end] = disp
            promos.append({"promotion_id": f"PR-{len(promos) + 1:05d}", "product_id": p["product_id"],
                           "start": cal[t].isoformat(), "end": cal[end - 1].isoformat(), "discount": disc,
                           "display": disp, "stores": stores})
            t = end + int(rnd.exponential(365 / w.promos_per_year)) + 10
    mu = np.zeros((w.stores, n_p, w.days))
    for j, p in enumerate(products):
        de = np.array(w.dow_effect[p["category"]])[dow]
        season = 1 + p["season_amp"] * np.sin(2 * np.pi * (doy - p["season_phase"]) / 365.25)
        he = np.ones(w.days)
        for kind in range(1, 6):
            he[hol == kind] = w.holiday_effect[p["category"]][kind - 1]
        trend = np.exp(rnd.normal(0, 0.1, w.stores)[:, None] * np.arange(w.days)[None, :] / 365)
        lift = np.exp(p["elasticity"] * discount[:, j, :]) * np.where(display[:, j, :] > 0, 1.3, 1.0)
        mu[:, j, :] = p["base"] * store_scale[:, None] * (de * season * he)[None, :] * trend * lift
    k = w.dispersion
    sales = rnd.negative_binomial(k, k / (k + mu)).astype(np.int32)
    return {"dates": [d.isoformat() for d in cal], "holiday": hol, "products": products,
            "stores": [f"S{i + 1:02d}" for i in range(w.stores)], "store_scale": store_scale,
            "promotions": promos, "sales": sales, "discount": discount.astype(np.float32),
            "display": display.astype(np.int8)}
