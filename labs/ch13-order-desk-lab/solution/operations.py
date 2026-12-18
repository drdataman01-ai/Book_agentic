"""Operations' allocation policy and reservations (owner: Operations).

The allocation agent calls this code; it never decides allocation itself.
  - authorize: identity travels, trust does not. The caller and the rep it acts
    for are checked against operations' own policy on every request.
  - propose: free stock only (never stock committed to other customers), from
    the warehouses closest to the ship-to city. A shortfall needs a planner.
  - reserve: a proposal becomes a reservation held for four hours; only a
    confirmation turns it into an allocation. Dry runs reserve nothing.
Results never name other customers: committed stock appears as a count.
"""
import json
import os
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

from .data import get

HOLD_HOURS = 4
CALLERS = {"order-desk@sales": "SALES"}                 # registered A2A clients and their department
ROLE_LIMIT = {"field": 500, "inside": 200}              # units per line a rep may reserve
DB = Path(os.environ.get("OPS_DB", Path(__file__).resolve().parents[1] / "runs" / "operations.db"))
START = datetime(2026, 12, 14, 9, 0)


def clock() -> datetime:
    """Operations' clock: 09:00 on 14 December, or the simulated time in OPS_CLOCK_FILE."""
    f = os.environ.get("OPS_CLOCK_FILE")
    if f and Path(f).exists():
        return datetime.fromisoformat(Path(f).read_text().strip())
    return START


class Operations:
    def __init__(self, path: Path | None = None, clock=None):
        path = Path(path or DB)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("create table if not exists reservations (id text primary key, order_id text, lines text, "
                        "status text, created text, expires text, cost_center text, rep text)")
        self.db.execute("create table if not exists audit (at text, caller text, rep text, cost_center text, "
                        "action text, detail text)")
        self.clock = clock or globals()["clock"]

    def log(self, meta, action, detail):
        self.db.execute("insert into audit values (?,?,?,?,?,?)", (self.clock().isoformat(), meta.get("caller"),
                        meta.get("on_behalf_of"), meta.get("cost_center"), action, json.dumps(detail)))
        self.db.commit()

    def authorize(self, meta: dict, lines: list[dict]) -> str | None:
        """None if allowed, otherwise the reason for refusal."""
        if meta.get("caller") not in CALLERS:
            return f"caller {meta.get('caller')!r} is not a registered client of the allocation agent"
        role = get("reps.json").get(meta.get("on_behalf_of") or "")
        if role is None:
            return f"rep {meta.get('on_behalf_of')!r} is not a Harbor sales rep"
        over = [l for l in lines if l["qty"] > ROLE_LIMIT[role]]
        if over:
            return f"{role} sales reps may reserve at most {ROLE_LIMIT[role]} units per line"
        if not meta.get("cost_center"):
            return "no cost center: every task must carry the calling department's cost center"
        return None

    def free(self, warehouse: str, sku: str) -> dict:
        s = get("stock.json")[warehouse][sku]
        committed = sum(c["qty"] for c in s["commitments"])
        held = 0
        now = self.clock().isoformat()
        for lines, in self.db.execute("select lines from reservations where status in ('held','allocated') "
                                      "and (status='allocated' or expires > ?)", (now,)):
            held += sum(l["qty"] for l in json.loads(lines) if l["sku"] == sku and l["warehouse"] == warehouse)
        return {"warehouse": warehouse, "on_hand": s["on_hand"], "committed_to_other_customers": committed,
                "reserved": held, "free": max(0, s["on_hand"] - committed - held)}

    def availability(self, sku: str) -> list[dict]:
        return [self.free(w, sku) for w in get("warehouses.json")]

    def propose(self, lines: list[dict], ship_to: str) -> dict:
        lanes = get("lanes.json")[ship_to]
        out, short = [], []
        for line in lines:
            need = line["qty"]
            for w in sorted(lanes, key=lambda w: (lanes[w], -self.free(w, line["sku"])["free"])):
                take = min(need, self.free(w, line["sku"])["free"])
                if take:
                    out.append({"sku": line["sku"], "warehouse": w, "qty": take})
                    need -= take
                if not need:
                    break
            if need:
                short.append({"sku": line["sku"], "short": need})
        return {"lines": out, "shortfall": short}

    def reserve(self, order_id: str, lines: list[dict], ship_to: str, meta: dict) -> dict:
        refusal = self.authorize(meta, lines)
        if refusal:
            self.log(meta, "rejected", {"order_id": order_id, "reason": refusal})
            return {"status": "rejected", "reason": refusal}
        p = self.propose(lines, ship_to)
        if p["shortfall"]:
            self.log(meta, "planner_needed", {"order_id": order_id, "shortfall": p["shortfall"]})
            return {"status": "planner_needed", "proposal": p["lines"], "shortfall": p["shortfall"]}
        if meta.get("dry_run"):                       # shadow mode: the same answer, nothing held
            self.log(meta, "reserved_dry_run", {"order_id": order_id})
            return {"status": "reserved", "dry_run": True, "reservation_id": f"DRYRUN-{order_id}",
                    "expires_at": (self.clock() + timedelta(hours=HOLD_HOURS)).isoformat(timespec="minutes"),
                    "lines": p["lines"]}
        now = self.clock()
        rid = f"RSV-{self.db.execute('select count(*) from reservations').fetchone()[0] + 1:06d}"
        expires = now + timedelta(hours=HOLD_HOURS)
        self.db.execute("insert or replace into reservations values (?,?,?,?,?,?,?,?)",
                        (rid, order_id, json.dumps(p["lines"]), "held", now.isoformat(), expires.isoformat(),
                         meta["cost_center"], meta["on_behalf_of"]))
        self.log(meta, "reserved", {"order_id": order_id, "reservation": rid})
        return {"status": "reserved", "reservation_id": rid, "expires_at": expires.isoformat(timespec="minutes"),
                "lines": p["lines"]}

    def confirm(self, reservation_id: str, meta: dict) -> dict:
        row = self.db.execute("select status, expires from reservations where id=?", (reservation_id,)).fetchone()
        if row is None:
            return {"status": "unknown", "reservation_id": reservation_id}
        status, expires = row
        if status == "held" and expires <= self.clock().isoformat():
            self.db.execute("update reservations set status='expired' where id=?", (reservation_id,))
            self.db.commit()
            return {"status": "expired", "reservation_id": reservation_id}
        if status == "held":
            self.db.execute("update reservations set status='allocated' where id=?", (reservation_id,))
            self.db.commit()
            self.log(meta, "allocated", {"reservation": reservation_id})
        return {"status": "allocated" if status in ("held", "allocated") else status, "reservation_id": reservation_id}
