"""Card-history MCP server for Northgate Bank (Chapter 8; owner: Cards team).

Three read-only tools, with data minimization built in: card numbers are
masked to their last four digits, no names are returned, and history goes
back at most 90 days before the transaction under review.
"""
import os
import sys

import numpy as np
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from northgate import store

server = MCPServer("northgate-card-history")
READ = ToolAnnotations(read_only_hint=True)


def _txn(transaction_id):
    t = store.transactions()
    i = t["index"].get(int(transaction_id))
    return t, i


@server.tool(annotations=READ)
def recent_txns(transaction_id: int, limit: int = 15) -> dict:
    """The cardholder's transactions in the 90 days before this one (masked card, no names),
    newest first, at most 30."""
    t, i = _txn(transaction_id)
    if i is None:
        return {"ok": False, "error": "TXN_NOT_FOUND"}
    card, day = t["card"][i], int(t["day"][i])
    rows = np.flatnonzero((t["card"] == card) & (t["day"] >= day - 90) & (t["day"] < day))
    rows = rows[np.argsort(-t["day"][rows])][: max(1, min(int(limit), 30))]
    m = store.merchants()
    return {"ok": True, "card": f"**** {int(store.cards()['last4'][card])}",
            "count_90_days": int(((t["card"] == card) & (t["day"] >= day - 90) & (t["day"] < day)).sum()),
            "transactions": [{"date": store.day_to_date(t["day"][r]), "amount": round(float(t["amount"][r]), 2),
                              "merchant_category": str(m["category"][t["merchant"][r]]),
                              "channel": str(t["channel"][r]), "new_device": bool(t["new_device"][r])}
                             for r in rows]}


@server.tool(annotations=READ)
def devices(transaction_id: int) -> dict:
    """Whether this transaction's device was new for the card, and how often new devices
    appeared on the card in the 90 days before."""
    t, i = _txn(transaction_id)
    if i is None:
        return {"ok": False, "error": "TXN_NOT_FOUND"}
    card, day = t["card"][i], int(t["day"][i])
    prior = (t["card"] == card) & (t["day"] >= day - 90) & (t["day"] < day)
    return {"ok": True, "this_device_new": bool(t["new_device"][i]),
            "new_devices_last_90_days": int(t["new_device"][prior].sum()),
            "transactions_last_90_days": int(prior.sum())}


@server.tool(annotations=READ)
def merchant_profile(transaction_id: int) -> dict:
    """The merchant's category and its observed fraud rate."""
    t, i = _txn(transaction_id)
    if i is None:
        return {"ok": False, "error": "TXN_NOT_FOUND"}
    m, mid = store.merchants(), int(t["merchant"][i])
    return {"ok": True, "merchant": f"M-{mid:05d}", "category": str(m["category"][mid]),
            "fraud_rate": float(m["merchant_risk"][mid])}


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        server.run(transport="stdio")
    else:
        server.run(transport="streamable-http", host="0.0.0.0",
                   port=int(os.environ.get("PORT", "8080")), stateless_http=True)
