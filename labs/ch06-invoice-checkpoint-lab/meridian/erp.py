"""Meridian's ERP (owner: ERP team): suppliers, purchase orders, receipts, paid invoices.

The workflow reads it in process when you run the lab on your computer;
erp_server.py offers the same three tools of Table 6.3 over MCP.
"""
import json
from datetime import date, timedelta
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"


class ERP:
    def __init__(self, path: Path = DATA / "erp.json"):
        if not path.exists():
            raise FileNotFoundError(f"{path} is missing: run `python make_data.py` first")
        data = json.loads(path.read_text())
        self.suppliers = data["suppliers"]
        self.purchase_orders = data["purchase_orders"]
        self.receipts = data["receipts"]
        self.stats = data["supplier_stats"]
        self.paid_by_supplier: dict[str, list[dict]] = {}
        for inv in data["paid_invoices"]:
            self.paid_by_supplier.setdefault(inv["supplier_id"], []).append(inv)

    def supplier(self, supplier_id: str) -> dict | None:
        return self.suppliers.get(supplier_id)

    def get_po(self, po_id: str) -> dict | None:
        return self.purchase_orders.get(po_id)

    def get_receipts(self, po_id: str) -> list[dict]:
        return self.receipts.get(po_id, [])

    def find_similar(self, supplier_id: str, total: float, invoice_date: str,
                     window_days: int = 120) -> list[dict]:
        """Invoices from this supplier paid in the window before invoice_date.

        Returns every such invoice, newest first; the duplicate check in
        controls.py decides which ones are duplicates.
        """
        day = date.fromisoformat(invoice_date)
        start = (day - timedelta(days=window_days)).isoformat()
        found = [p for p in self.paid_by_supplier.get(supplier_id, [])
                 if start <= p["invoice_date"] <= invoice_date]
        return sorted(found, key=lambda p: p["invoice_date"], reverse=True)

    def supplier_stats(self, supplier_id: str) -> dict:
        return self.stats.get(supplier_id, {"invoices": 0, "exceptions": 0, "problems": 0})


@lru_cache(maxsize=1)
def get_erp() -> ERP:
    return ERP()
