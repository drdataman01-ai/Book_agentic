"""The pinned foundation model: Chronos-2, run through chronos-forecasting.

    pip install -r requirements-tsfm.txt
    python pin_model.py                 # records the model's exact revision in model_pin.json
    python backtest.py --tsfm chronos

The model is loaded at the revision recorded in model_pin.json, so that the
backtest, the nightly batch and what_if all use exactly the validated weights.
Promotions and holidays are passed as known-future covariates.
"""
import json
from pathlib import Path

import numpy as np

PIN = Path(__file__).resolve().parents[1] / "model_pin.json"
QUANTILES = [round(0.1 * k, 1) for k in range(1, 10)]
CONTEXT = 512


def pinned():
    if not PIN.exists():
        raise SystemExit("model_pin.json is missing: run `python pin_model.py` first")
    return json.loads(PIN.read_text())


class Chronos2:
    name = "foundation_model"

    def __init__(self, device: str | None = None):
        import torch
        from chronos import BaseChronosPipeline
        pin = pinned()
        self.version = f"{pin['model']}@{pin['revision'][:12]} (chronos-forecasting {pin['package']})"
        device = device or ("cuda" if torch.cuda.is_available() else "cpu")
        self.pipeline = BaseChronosPipeline.from_pretrained(pin["model"], revision=pin["revision"],
                                                            device_map=device)

    def predict(self, sales, discount, display, holiday, origin, horizon=7, batch_size=256):
        start = max(0, origin - CONTEXT)
        hol = np.asarray(holiday, dtype=np.float32)
        inputs = [{"target": sales[i, start:origin].astype(np.float32),
                   "past_covariates": {"discount": discount[i, start:origin].astype(np.float32),
                                       "display": display[i, start:origin].astype(np.float32),
                                       "holiday": hol[start:origin]},
                   "future_covariates": {"discount": discount[i, origin:origin + horizon].astype(np.float32),
                                         "display": display[i, origin:origin + horizon].astype(np.float32),
                                         "holiday": hol[origin:origin + horizon]}}
                  for i in range(sales.shape[0])]
        quantiles, _ = self.pipeline.predict_quantiles(inputs, prediction_length=horizon,
                                                       quantile_levels=QUANTILES, batch_size=batch_size)
        q = np.stack([t[0].numpy() for t in quantiles])          # (series, horizon, 9)
        return np.maximum.accumulate(np.maximum(q, 0), axis=-1)
