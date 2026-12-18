"""Scoring MCP server for Northgate Bank (Chapter 8; owner: Fraud analytics).

Two read-only tools. explain_score returns what was recorded at
authorization -- the score, the model version and the five features with
the largest attributions -- and never rescores. similar_cases finds
confirmed past cases with similar attribution profiles. There is
deliberately no score(features) tool (Section 8.4).

LAB STEP 2: complete explain_score and similar_cases, then run
    python -m pytest tests/test_servers.py -q
The completed version is in solution/scoring_server.py (`python use_solution.py`).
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
    # TODO: look the transaction up (store.transactions()["index"]) and read the attributions
    # recorded at authorization (store.attributions). If either is missing, return
    # {"ok": False, "error": "NO_RECORDED_SCORE"}. Otherwise return ok, transaction_id, the
    # recorded score (store.decisions()["score_of"]), the model version (store.model_card())
    # and "top_factors": the five factors with the largest absolute attribution, each as
    # {"factor", "attribution", "value", "cardholder_typical"} (use _typical). Never rescore.
    raise NotImplementedError("Lab step 2: complete explain_score")

@server.tool(annotations=READ)
def similar_cases(transaction_id: int, k: int = 5) -> dict:
    """Up to ten confirmed past cases whose attribution profiles are most like this
    transaction's, with their outcomes (fraud or legitimate)."""
    # TODO: compare this transaction's recorded attribution vector with each past case's
    # (store.library()["contrib"]) by cosine similarity, and return the k most similar
    # (at most ten) as {"case_id", "similarity", "outcome", "amount", "date"}.
    raise NotImplementedError("Lab step 2: complete similar_cases")


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        server.run(transport="stdio")
    else:
        server.run(transport="streamable-http", host="0.0.0.0",
                   port=int(os.environ.get("PORT", "8080")), stateless_http=True)
