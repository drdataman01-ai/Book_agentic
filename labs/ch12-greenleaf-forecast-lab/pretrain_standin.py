"""Pretrain the offline stand-in for the foundation model on another retailer's series.

    python pretrain_standin.py          # about twenty seconds

The corpus comes from the same kind of generator with a different seed, a
different store count and different category effects, so that the stand-in
meets Greenleaf's series for the first time in the backtest. The nine models
are written to models/standin/ and committed, so you need not run this.
"""
import time
from datetime import date

import lightgbm as lgb
import numpy as np

from greenleaf.simulate import World, make_world
from greenleaf.standin import MIN_CONTEXT, MODEL_DIR, QUANTILES, features

HORIZON = 14                       # the nightly batch forecasts two weeks


def corpus():
    rnd = np.random.default_rng(99)
    w = World(seed=2024, stores=30, products_per_category=10, start=date(2022, 1, 3), days=1100,
              base_mean=14.0, dispersion=6.0, promos_per_year=8.0)
    # another retailer: its own weekly pattern and holiday effects
    w.holiday_effect = {c: [float(v * rnd.uniform(0.8, 1.25)) for v in vals] for c, vals in w.holiday_effect.items()}
    w.dow_effect = {c: [float(v * rnd.uniform(0.9, 1.1)) for v in vals] for c, vals in w.dow_effect.items()}
    return make_world(w)


def main():
    t0 = time.time()
    c = corpus()
    S, P, T = c["sales"].shape
    sales = c["sales"].reshape(S * P, T).astype(float)
    disc, disp = c["discount"].reshape(S * P, T), c["display"].reshape(S * P, T)
    X, Y = [], []
    rnd = np.random.default_rng(7)
    for origin in range(MIN_CONTEXT, T - HORIZON, 3):
        x, scale = features(sales, disc, disp, c["holiday"], origin, HORIZON)
        y = sales[:, origin:origin + HORIZON] / scale[:, None]
        keep = rnd.random(len(x)) < 0.07
        X.append(x[keep]); Y.append(y.reshape(-1)[keep])
    X, Y = np.concatenate(X), np.concatenate(Y)
    print(f"corpus: {sales.shape[0]:,} series x {T} days; {len(X):,} training rows ({time.time() - t0:.0f} s)")
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    for q in QUANTILES:
        params = {"objective": "quantile", "alpha": q, "learning_rate": 0.08, "num_leaves": 31,
                  "min_data_in_leaf": 200, "verbose": -1, "num_threads": 2, "seed": 1, "deterministic": True,
                  "force_row_wise": True}
        ds = lgb.Dataset(X, Y, categorical_feature=[1, 14], free_raw_data=False)
        model = lgb.train(params, ds, num_boost_round=150)
        model.save_model(str(MODEL_DIR / f"q{q:.1f}.txt"))
        print(f"  q{q:.1f} trained ({time.time() - t0:.0f} s)")


if __name__ == "__main__":
    main()
