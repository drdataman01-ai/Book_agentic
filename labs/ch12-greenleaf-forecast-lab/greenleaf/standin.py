"""The offline stand-in for the time-series foundation model.

A real foundation model is pretrained on many other series and forecasts new
ones zero-shot. The stand-in imitates that: nine quantile models (LightGBM),
pretrained by pretrain_standin.py on a corpus of another retailer's synthetic
series, never on Greenleaf's. Like Chronos-2, it sees each series' history
(scaled by its recent mean) and known-future covariates: discount, display and
holiday type. It is not Chronos-2, and its accuracy says nothing about any real
model; run the backtest with --tsfm chronos to measure the pinned model itself.
"""
from pathlib import Path

import numpy as np

QUANTILES = [round(0.1 * k, 1) for k in range(1, 10)]
MODEL_DIR = Path(__file__).resolve().parents[1] / "models" / "standin"
VERSION = "standin-gbm-quantile@1.0 (offline stand-in for amazon/chronos-2)"
MIN_CONTEXT = 400


def features(sales, discount, display, holiday, origin, horizon=7, weekday0=0):
    """Rows (series x horizon) of features for forecasting days origin..origin+horizon-1."""
    y = sales[:, :origin]
    S = y.shape[0]
    scale = y[:, -28:].mean(axis=1) + 1.0
    last7 = y[:, -7:] / scale[:, None]
    rows = []
    for h in range(horizon):
        t = origin + h
        k0 = h // 7 + 1                                   # the latest same weekday before the origin
        same_dow = np.stack([y[:, t - 7 * k] for k in range(k0, k0 + 4)], axis=1).mean(axis=1) / scale
        ly_scale = y[:, t - 364 - 28:t - 364].mean(axis=1) + 1.0
        lag364 = y[:, t - 364] / ly_scale
        cols = [np.full(S, h), np.full(S, (t + weekday0) % 7), *last7.T, same_dow,
                y[:, -7:].mean(axis=1) / scale, lag364, discount[:, t], display[:, t], np.full(S, holiday[t]),
                discount[:, origin - 28:origin].mean(axis=1), discount[:, t - 364], np.full(S, holiday[t - 364])]
        rows.append(np.stack(cols, axis=1))
    return np.stack(rows, axis=1).reshape(S * horizon, -1), scale


class StandIn:
    name = "foundation_model"
    version = VERSION

    def __init__(self):
        import lightgbm as lgb
        self.models = [lgb.Booster(model_file=str(MODEL_DIR / f"q{q:.1f}.txt")) for q in QUANTILES]

    def predict(self, sales, discount, display, holiday, origin, horizon=7):
        X, scale = features(sales, discount, display, holiday, origin, horizon)
        q = np.stack([m.predict(X) for m in self.models], axis=-1).reshape(sales.shape[0], horizon, -1)
        q = np.maximum.accumulate(np.maximum(q, 0), axis=-1)        # quantiles must not cross
        return q * scale[:, None, None]
