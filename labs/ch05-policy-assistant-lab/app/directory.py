"""Step 2 of the grounded design: read the employee's profile from the HR directory.

The HR directory is an MCP server owned by HR Systems. If DIRECTORY_URL is
set (after you deploy it in Lab step 5), this calls the deployed server with
the agent's own Google identity. Otherwise it starts hr_directory_server.py
on your computer.
"""
import asyncio
import concurrent.futures
import json
import os
import sys
from functools import lru_cache
from pathlib import Path

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

LAB_DIR = Path(__file__).resolve().parents[1]


async def _call(email: str) -> dict:
    async def call(session: ClientSession) -> dict:
        await session.initialize()
        result = await session.call_tool("get_profile", {"email": email})
        return result.structured_content or json.loads(result.content[0].text)

    if url := os.environ.get("DIRECTORY_URL"):
        import httpx2
        from google.auth.transport.requests import Request
        from google.oauth2 import id_token
        from mcp.client.streamable_http import streamable_http_client
        token = id_token.fetch_id_token(Request(), url.removesuffix("/mcp"))
        async with httpx2.AsyncClient(headers={"Authorization": f"Bearer {token}"}) as http, \
                streamable_http_client(url, http_client=http) as (read, write, *_), \
                ClientSession(read, write) as session:
            return await call(session)
    params = StdioServerParameters(command=sys.executable,
                                   args=[str(LAB_DIR / "hr_directory_server.py"), "--stdio"])
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        return await call(session)


@lru_cache(maxsize=1024)
def get_profile(email: str) -> dict:
    """Return {'country', 'grade', 'is_manager', 'email'}; raise LookupError if unknown.

    Runs the MCP call on its own thread, so it can be used from ADK callbacks.
    """
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        result = pool.submit(asyncio.run, _call(email)).result(timeout=30)
    if not result.get("ok"):
        raise LookupError(f"{email} is not in the HR directory")
    return {k: result[k] for k in ("email", "country", "grade", "is_manager")}
