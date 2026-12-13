"""Lab step 4: the nightly batch writes the winner's forecasts to the store.

    python publish_forecasts.py                   # nights of 29 and 30 November
    python publish_forecasts.py --feed-drop 1     # the second night's feed has lost one store's last week

Reads runs/decision.json for the winner and forecasts the next 14 days for all
2,000 series. Before publishing, it compares the new forecasts with the
previous night's for the same days: if more than 2% of series move by more than
30% in the next three days, it refuses to publish and alerts the analytics team instead (Section 11.6),
and get_forecast keeps serving the previous night.
"""
import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np

from greenleaf import store
from greenleaf.data import load
from greenleaf.forecasters import MovingAverage, SeasonalETS
from greenleaf.tsfm import foundation_model

LAB = Path(__file__).resolve().parent
HORIZON = 14
MAX_MOVED_SHARE, MOVE = 0.02, 0.30


def forecaster(winner, backend):
    return {"moving_average": MovingAverage, "seasonal_ets": SeasonalETS}.get(winner, lambda: foundation_model(backend))()


def forecast(f, sales, d, origin):
    if hasattr(f, "forecast"):
        return np.concatenate([f.forecast(origin), f.forecast(origin)], axis=1)[:, :HORIZON]   # weekly pattern repeats
    return f.predict(sales, d["discount"], d["display"], d["holiday"], origin, HORIZON)


def drift(con, night, q, d, origin):
    """Share of series whose median moves by more than MOVE against the previous night for the same days."""
    prev = store.latest_night(con)
    if prev is None:
        return 0.0, None
    old = {}
    for s, p, day, qs in con.execute("select store, product, day, quantiles from forecasts where night=?", (prev,)):
        old[(s, p, day)] = json.loads(qs)[4]
    moved = []
    for i, (s, p) in enumerate(d["series"]):
        diffs = [abs(q[i, h, 4] - old[(s, p, d["dates"][origin + h])]) / max(old[(s, p, d["dates"][origin + h])], 1.0)
                 for h in range(HORIZON) if (s, p, d["dates"][origin + h]) in old]
        moved.append(bool(diffs) and max(diffs[:3]) > MOVE)
    return float(np.mean(moved)), prev


def publish(night_origin, d, f, con, sales):
    night = d["dates"][night_origin - 1]
    t0 = time.time()
    q = forecast(f, sales, d, night_origin)
    seconds = time.time() - t0
    share, prev = drift(con, night, q, d, night_origin)
    if share > MAX_MOVED_SHARE:
        print(f"night {night}: REFUSED to publish: {share:.1%} of series moved more than {MOVE:.0%} "
              f"against {prev} (limit {MAX_MOVED_SHARE:.0%}). Alerting analytics; get_forecast keeps serving {prev}.")
        return False
    rows = [(s, p, d["dates"][night_origin + h], h, q[i, h]) for i, (s, p) in enumerate(d["series"]) for h in range(HORIZON)]
    store.write_batch(con, night, rows, f.version)
    print(f"night {night}: published {len(d['series']):,} series x {HORIZON} days with {f.version} "
          f"in {seconds:.1f} s; {share:.1%} of series moved more than {MOVE:.0%}")
    return True


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--tsfm", choices=["standin", "chronos"], default="standin")
    parser.add_argument("--feed-drop", type=int, default=0, metavar="STORES",
                        help="on the second night, the feed has lost this many stores' sales for the past week")
    args = parser.parse_args(argv)
    decision = json.loads((LAB / "runs/decision.json").read_text())
    d = load()
    f = forecaster(decision["winner"], args.tsfm)
    con = store.connect()
    con.execute("delete from forecasts"); con.execute("delete from published"); con.commit()
    T = d["history_days"]
    publish(T - 1, d, f, con, d["sales"])
    sales = d["sales"].copy()
    if args.feed_drop:
        per_store = len(d["products"])
        sales[: args.feed_drop * per_store, T - 7:T] = 0
        print(f"(feed drop: the feed has lost {args.feed_drop} store(s)' sales for {d['dates'][T - 7]} to {d['dates'][T - 1]})")
    ok = publish(T, d, f, con, sales)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
