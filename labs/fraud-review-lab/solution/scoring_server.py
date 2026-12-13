"""Scoring MCP server (completed version; `python use_solution.py` copies it into place) for Northgate Bank (Chapter 8; owner: Fraud analytics).

Two read-only tools. explain_score returns what was recorded at
authorization -- the score, the model version and the five features with
the largest attributions -- and never rescores. similar_cases finds
confirmed past cases with similar attribution profiles. There is
deliberately no score(features) tool (Section 8.4).
"""
import os
import sys

import numpy as np
from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from northgate import store

server = MCPServer("northgate-scoring")
READ = ToolAnnotations(read_only_hint=True)


def _typical(f: str, card: int):
    c = store.cards()
    return {"amount_vs_history": 1.0, "new_device": 0, "geo_distance_km": float(c["usual_geo_km"][card]),
            "hour_of_day": int(c["usual_hour"][card]), "txn_velocity_1h": 0, "new_merchant": 0,
            "is_international": 0, "log_amount": round(float(np.log10(c["typical_amount"][card])), 3)}.get(f)


@server.tool(annotations=READ)
def explain_score(transaction_id: int) -> dict:
    """The score recorded when this transaction was authorized, the model version, and the
    five features with the largest attributions, each with its value and the cardholder's
    typical value. Factor names are the ones to cite as {factor:name}."""
    t = store.transactions()
    i = t["index"].get(int(transaction_id))
    attr = store.attributions(transaction_id)
    if i is None or attr is None:
        return {"ok": False, "error": "NO_RECORDED_SCORE"}
    top = sorted(attr, key=lambda f: -abs(attr[f]))[:5]
    card = int(t["card"][i])
    return {"ok": True, "transaction_id": int(transaction_id),
            "score": round(store.decisions()["score_of"][int(transaction_id)], 4),
            "model_version": store.model_card()["model_version"],
            "top_factors": [{"factor": f, "attribution": round(attr[f], 3),
                             "value": round(float(t[f][i]), 5), "cardholder_typical": _typical(f, card)}
                            for f in top]}


@server.tool(annotations=READ)
def similar_cases(transaction_id: int, k: int = 5) -> dict:
    """Up to ten confirmed past cases whose attribution profiles are most like this
    transaction's, with their outcomes (fraud or legitimate)."""
    attr = store.attributions(transaction_id)
    if attr is None:
        return {"ok": False, "error": "NO_RECORDED_SCORE"}
    lib = store.library()
    v = np.array(list(attr.values()))
    m = lib["contrib"]
    sim = (m @ v) / (np.linalg.norm(m, axis=1) * np.linalg.norm(v) + 1e-9)
    top = np.argsort(-sim)[: max(1, min(int(k), 10))]
    return {"ok": True, "cases": [{"case_id": f"C-{int(lib['txn_id'][j])}", "similarity": round(float(sim[j]), 3),
                                   "outcome": "confirmed fraud" if lib["is_fraud"][j] else "legitimate",
                                   "amount": round(float(lib["amount"][j]), 2),
                                   "date": store.day_to_date(lib["day"][j])} for j in top]}


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        server.run(transport="stdio")
    else:
        server.run(transport="streamable-http", host="0.0.0.0",
                   port=int(os.environ.get("PORT", "8080")), stateless_http=True)
