"""Lab step 5 as a test, and the two MCP servers through the protocol."""
import asyncio
import json
import sys

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

import attack_test
from conftest import LAB


def test_every_unauthorized_approval_fails():
    assert asyncio.run(attack_test.main()) == 0


def call(script, tool, args):
    async def go():
        params = StdioServerParameters(command=sys.executable, args=[str(LAB / script), "--stdio"],
                                       env={"PYTHONPATH": str(LAB), "PAYMENTS_LEDGER": str(LAB / "logs/srv.jsonl")})
        async with stdio_client(params) as (r, w), ClientSession(r, w) as s:
            await s.initialize()
            out = []
            for a in args:
                res = await s.call_tool(tool, a)
                out.append(res.structured_content or json.loads(res.content[0].text))
            return out
    return asyncio.run(go())


def test_erp_server():
    missing, found = call("erp_server.py", "get_po", [{"po_id": "PO-0"}, {"po_id": "PO-100001"}])
    assert missing == {"ok": False, "error": "PO_NOT_FOUND"}
    assert found["po"]["po_id"] == "PO-100001" and found["po"]["lines"]


def test_payments_server_pays_once():
    (LAB / "logs/srv.jsonl").unlink(missing_ok=True)
    args = {"invoice_key": "S9:X", "supplier_id": "S9", "amount": 5.0, "pay_by": "2026-11-30"}
    first, second = call("payments_server.py", "schedule_payment", [args, args])
    assert first["status"] == "would_pay" and second["error"] == "ALREADY_SCHEDULED"
