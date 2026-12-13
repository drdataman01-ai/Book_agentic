"""The forecast store: the nightly batch writes here, get_forecast reads here.

One row per series, night and forecast day, with the quantiles 0.1..0.9, the
model version and when it was produced. what_if calls are counted per night.
"""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB = Path(__file__).resolve().parents[1] / "runs" / "forecasts.db"

SCHEMA = """
create table if not exists forecasts (night text, store text, product text, day text, horizon int,
    quantiles text, model_version text, produced_at text, primary key (night, store, product, day));
create table if not exists published (night text primary key, model_version text, produced_at text, series int);
create table if not exists what_if_calls (night text, n int, primary key (night));
"""


def connect(path: Path = DB) -> sqlite3.Connection:
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.executescript(SCHEMA)
    return con


def write_batch(con, night, rows, model_version):
    """rows: (store, product, day, horizon, [9 quantiles])."""
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    con.executemany("insert or replace into forecasts values (?,?,?,?,?,?,?,?)",
                    [(night, s, p, d, h, json.dumps([round(float(x), 2) for x in q]), model_version, now)
                     for s, p, d, h, q in rows])
    con.execute("insert or replace into published values (?,?,?,?)",
                (night, model_version, now, len({(r[0], r[1]) for r in rows})))
    con.commit()


def latest_night(con):
    row = con.execute("select night from published order by night desc limit 1").fetchone()
    return row[0] if row else None


def read(con, store, product, horizon_days):
    night = latest_night(con)
    rows = con.execute("select day, quantiles, model_version, produced_at from forecasts where night=? and "
                       "store=? and product=? and horizon<? order by day", (night, store, product, horizon_days)).fetchall()
    return night, rows


def count_what_if(con, night, budget):
    """Count one what_if call against the night's budget. False when the budget is spent."""
    n = (con.execute("select n from what_if_calls where night=?", (night,)).fetchone() or [0])[0]
    if n >= budget:
        return False
    con.execute("insert or replace into what_if_calls values (?,?)", (night, n + 1))
    con.commit()
    return True
