"""The forecast server, owned by supply-chain analytics, as an MCP server (Chapter 12).

    python publish_forecasts.py           # the nightly batch fills the store first
    python forecast_server.py             # streamable HTTP on port 8093
    python forecast_server.py --stdio

TSFM_BACKEND=chronos makes what_if run the pinned Chronos-2 instead of the
offline stand-in; WHAT_IF_BUDGET sets the calls allowed per night (default 25).
"""
import os
import sys

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from greenleaf import service, store
from greenleaf.data import load

server = MCPServer("greenleaf-forecasts")


@server.tool(annotations=ToolAnnotations(read_only_hint=True))
def get_forecast(store_id: str, product_id: str, horizon_days: int = 7) -> dict:
    """The stored quantile forecast (10th to 90th percentiles by day) from the nightly batch, with the model
    version and when it was produced. Never runs a model."""
    with store.connect() as con:          # one connection per call: tools run in worker threads
        return service.get_forecast(con, store_id, product_id, horizon_days)


@server.tool(annotations=ToolAnnotations(read_only_hint=True))
def what_if(store_id: str, product_id: str, promotion_id: str) -> dict:
    """Rerun the foundation model for one series with a promotion's discount and display as covariates and
    return the changed quantiles next to tonight's. Counted against a nightly budget."""
    with store.connect() as con:
        return service.what_if(con, store_id, product_id, promotion_id)


@server.tool(annotations=ToolAnnotations(read_only_hint=True))
def list_promotions(product_id: str) -> list[dict]:
    """Scheduled and proposed promotions for one product in the next two weeks."""
    return [{k: p[k] for k in ("promotion_id", "status", "start", "end", "discount", "display")}
            for p in load()["promotions"] if p["product_id"] == product_id and p["status"] != "past"]


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        server.run(transport="stdio")
    else:
        server.run(transport="streamable-http", host="0.0.0.0", port=int(os.environ.get("PORT", "8093")),
                   stateless_http=True)
