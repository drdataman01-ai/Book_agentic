"""Lab step 2: a rolling-origin backtest over the last 26 weeks.

    python backtest.py                    # moving average, seasonal ETS and the offline stand-in
    python backtest.py --tsfm chronos     # the pinned Chronos-2 (requirements-tsfm.txt, pin_model.py)

Every Monday of the last 26 weeks is an origin: each forecaster sees only the
sales before it and forecasts the next seven days' quantiles. Each product is
ordered at its critical ratio through the newsvendor rule, and the order is
scored against what actually sold. Writes runs/backtest.json (the summary that
decide.py reads) and runs/backtest.md (the table for the deliverable).
"""
import argparse
import json
import time
from pathlib import Path

import numpy as np

from greenleaf.data import critical_ratio, load
from greenleaf.forecasters import MovingAverage, SeasonalETS
from greenleaf.metrics import pinball, quantile_at, simulated_profit
from greenleaf.tsfm import foundation_model

LAB = Path(__file__).resolve().parent
WEEKS = 26


def run(forecaster, d, origins):
    """Score one forecaster over all origins: per series and day, order, profit, pinball, error."""
    cr = critical_ratio(d["economics"])
    out = {k: [] for k in ("order", "profit", "pinball", "abs_err", "demand")}
    for o in origins:
        if hasattr(forecaster, "forecast"):
            q = forecaster.forecast(o)
        else:
            q = forecaster.predict(d["sales"], d["discount"], d["display"], d["holiday"], o)
        y = d["sales"][:, o:o + 7]
        f = quantile_at(q, cr)
        order = np.round(f)
        out["order"].append(order)
        out["profit"].append(simulated_profit(order, y, d["economics"]))
        out["pinball"].append(pinball(y, f, cr))
        out["abs_err"].append(np.abs(y - q[..., 4]))
        out["demand"].append(y)
    return {k: np.concatenate(v, axis=1) for k, v in out.items()}


def summarise(r, d, origins, mask=None):
    """Totals over the cells in mask (series x backtest day)."""
    mask = np.ones_like(r["profit"], bool) if mask is None else mask
    price = d["economics"][:, 0][:, None].repeat(mask.shape[1], 1)
    sold = np.minimum(r["order"], r["demand"])
    waste = r["order"] - sold
    y = d["sales"]
    naive = np.mean(np.abs(y[:, 7:origins[0]] - y[:, :origins[0] - 7]), axis=1)[:, None].repeat(mask.shape[1], 1)
    return {"pinball_at_cr": float(r["pinball"][mask].mean()),
            "mase": float((r["abs_err"] / np.maximum(naive, 1e-9))[mask].mean()),
            "profit": float(r["profit"][mask].sum()),
            "waste_pct_of_sales": float(100 * (waste * price)[mask].sum() / (sold * price)[mask].sum()),
            "availability_pct": float(100 * (r["demand"] <= r["order"])[mask].mean())}


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--tsfm", choices=["standin", "chronos"], default="standin")
    args = parser.parse_args(argv)
    d = load()
    T = d["history_days"]
    origins = [T - 7 * k for k in range(WEEKS, 0, -1)]
    forecasters = [MovingAverage(), SeasonalETS(), foundation_model(args.tsfm)]
    days = np.arange(origins[0], T)
    promo = d["discount"][:, days] > 0
    holiday = np.broadcast_to(d["holiday"][days] > 0, promo.shape)
    summary = {"origins": [d["dates"][o] for o in origins], "series": len(d["series"]), "forecasters": {}}
    for f in forecasters:
        t0 = time.time()
        r = run(f, d, origins)
        entry = {"version": f.version, "seconds": round(time.time() - t0, 1),
                 "all": summarise(r, d, origins),
                 "promotion_days": summarise(r, d, origins, promo),
                 "holiday_days": summarise(r, d, origins, holiday),
                 "ordinary_days": summarise(r, d, origins, ~promo & ~holiday),
                 "by_category": {c: summarise(r, d, origins, np.broadcast_to((d["category"] == c)[:, None], promo.shape))
                                 for c in sorted(set(d["category"]))}}
        summary["forecasters"][f.name] = entry
        print(f"  {f.name:<17} {entry['seconds']:>5.1f} s   profit ${entry['all']['profit']:,.0f}")
    out = LAB / "runs"
    out.mkdir(exist_ok=True)
    (out / "backtest.json").write_text(json.dumps(summary, indent=1) + "\n")
    (out / "backtest.md").write_text(table(summary))
    print(table(summary))


def table(s):
    names = list(s["forecasters"])
    f = s["forecasters"]
    lines = [f"Backtest: {s['series']:,} series, {len(s['origins'])} weekly origins "
             f"({s['origins'][0]} to {s['origins'][-1]}), 7-day horizon", "",
             "| Metric | " + " | ".join(names) + " |", "|---|" + "---:|" * len(names)]
    rows = [("Pinball loss at critical ratio", "pinball_at_cr", "{:.3f}"), ("MASE (median)", "mase", "{:.3f}"),
            ("Simulated profit, 26 weeks", "profit", "${:,.0f}"), ("Waste, % of sales value", "waste_pct_of_sales", "{:.1f}%"),
            ("Availability (days without a stockout)", "availability_pct", "{:.1f}%")]
    for label, key, fmt in rows:
        lines.append(f"| {label} | " + " | ".join(fmt.format(f[n]["all"][key]) for n in names) + " |")
    lines += ["", "Simulated profit by kind of day and by category:", "",
              "| | " + " | ".join(names) + " |", "|---|" + "---:|" * len(names)]
    for part in ("ordinary_days", "promotion_days", "holiday_days"):
        lines.append(f"| {part.replace('_', ' ')} | " + " | ".join(f"${f[n][part]['profit']:,.0f}" for n in names) + " |")
    for c in f[names[0]]["by_category"]:
        lines.append(f"| {c} | " + " | ".join(f"${f[n]['by_category'][c]['profit']:,.0f}" for n in names) + " |")
    lines += ["", "Versions: " + "; ".join(f"{n} = {f[n]['version']}" for n in names), ""]
    return "\n".join(lines)


if __name__ == "__main__":
    main()
