"""ERP MCP server for Meridian Foods (Chapter 6; owner: ERP team).

The three read-only tools of Table 6.3. On your computer the workflow reads
the same ERP in process (meridian/erp.py); this server is how another team's
agent, or a deployed workflow, would reach it.
"""
import os
import sys

from mcp.server.mcpserver import MCPServer
from mcp.types import ToolAnnotations

from meridian.erp import get_erp

server = MCPServer("meridian-erp")


@server.tool(annotations=ToolAnnotations(read_only_hint=True))
def get_po(po_id: str) -> dict:
    """The purchase order: supplier, requester, cost centre and lines."""
    po = get_erp().get_po(po_id)
    return {"ok": True, "po": po} if po else {"ok": False, "error": "PO_NOT_FOUND"}


@server.tool(annotations=ToolAnnotations(read_only_hint=True))
def get_receipts(po_id: str) -> dict:
    """Goods receipts posted against a purchase order, line by line."""
    return {"ok": True, "receipts": get_erp().get_receipts(po_id)}


@server.tool(annotations=ToolAnnotations(read_only_hint=True))
def find_similar(supplier_id: str, total: float, invoice_date: str) -> dict:
    """Invoices from this supplier paid in the 120 days before invoice_date."""
    return {"ok": True, "paid_invoices": get_erp().find_similar(supplier_id, total, invoice_date)}


if __name__ == "__main__":
    if "--stdio" in sys.argv:
        server.run(transport="stdio")
    else:
        server.run(transport="streamable-http", host="0.0.0.0",
                   port=int(os.environ.get("PORT", "8080")), stateless_http=True)
