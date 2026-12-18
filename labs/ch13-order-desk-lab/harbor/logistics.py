"""Logistics' delivery options from the carrier systems (owner: Logistics)."""
from datetime import date, timedelta

from .data import get

CARRIERS = [("Gulf Freight", 0, 1.00), ("Magnolia Express LTL", -1, 1.65)]   # name, days faster, price factor


def delivery_options(warehouse: str, ship_to: str, units: int, ship_date: str) -> list[dict]:
    days = get("lanes.json")[ship_to][warehouse]
    start = date.fromisoformat(ship_date)
    out = []
    for name, faster, factor in CARRIERS:
        transit = max(1, days + faster)
        out.append({"carrier": name, "warehouse": warehouse, "arrives": (start + timedelta(days=transit)).isoformat(),
                    "cost_usd": round((180 + 2.2 * units * days) * factor, 2)})
    return sorted(out, key=lambda o: (o["arrives"], o["cost_usd"]))
