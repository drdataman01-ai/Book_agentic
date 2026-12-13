"""Finance's credit check (owner: Finance). Above the limit, a credit manager approves."""
import os
import sqlite3
from pathlib import Path

from .data import customer

DB = Path(os.environ.get("FINANCE_DB", Path(__file__).resolve().parents[1] / "runs" / "finance.db"))


class Finance:
    def __init__(self, path: Path | None = None):
        path = Path(path or DB)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.execute("create table if not exists requests (id text primary key, customer_id text, amount real, "
                        "reason text, status text)")

    def check_credit(self, customer_id: str, amount: float) -> dict:
        c = customer(customer_id)
        available = c["credit_limit"] - c["balance"]
        return {"customer_id": customer_id, "amount": round(amount, 2), "available": available,
                "within_limit": amount <= available,
                "status": "ok" if amount <= available else "over_limit"}

    def request_increase(self, customer_id: str, amount: float, reason: str) -> dict:
        n = self.db.execute("select count(*) from requests").fetchone()[0]
        rid = f"CR-{n + 1:05d}"
        self.db.execute("insert into requests values (?,?,?,?,?)", (rid, customer_id, amount, reason, "pending_approval"))
        self.db.commit()
        return {"request_id": rid, "status": "pending_approval",
                "note": "A credit manager decides; the quote is subject to approval until then."}
