"""Sales' quote workflow, run by the order desk as a sub-agent (owner: Sales)."""
from .data import customer, get


def build_quote(order: dict, allocation: dict, credit: dict, deliveries: list[dict]) -> dict:
    items = get("items.json")
    goods = sum(items[l["sku"]]["unit_price"] * l["qty"] for l in order["lines"])
    freight = sum(d["cost_usd"] for d in deliveries)
    reserved = allocation.get("status") == "reserved"
    return {"order_id": order["order_id"], "customer": customer(order["customer_id"])["name"],
            "goods_usd": round(goods, 2), "freight_usd": round(freight, 2), "total_usd": round(goods + freight, 2),
            "stock": "reserved" if reserved else "to be confirmed by operations",
            "reservation_id": allocation.get("reservation_id"), "hold_until": allocation.get("expires_at"),
            "credit": credit.get("status"), "credit_request": credit.get("request_id"),
            "arrives": max((d["arrives"] for d in deliveries), default=None),
            "conditions": ([] if reserved else ["stock not yet reserved"]) +
                          (["subject to credit approval"] if credit.get("status") == "pending_approval" else [])}
