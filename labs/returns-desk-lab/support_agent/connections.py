"""How the desk reaches its three MCP servers, locally or in the cloud."""
import json
import os
import sys
from pathlib import Path

import httpx2
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.tools.mcp_tool import (McpToolset, StdioConnectionParams,
                                       StreamableHTTPConnectionParams)
from google.auth.transport.requests import Request
from google.oauth2 import id_token
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from mcp.client.streamable_http import streamable_http_client

CODE_DIR = Path(__file__).resolve().parents[1]          # ch04/code
CUSTOMER = os.environ.get("CYMBAL_CUSTOMER", "C-1042")  # local testing only


def local_params(script: str) -> StdioServerParameters:
    """Start one of our MCP servers as a child process, for one customer."""
    return StdioServerParameters(
        command=sys.executable, args=[str(CODE_DIR / script), "--stdio"],
        env={**os.environ, "CYMBAL_CUSTOMER": CUSTOMER, "PYTHONPATH": str(CODE_DIR)})


def identity_headers(url: str, state) -> dict:
    """Two identities for a deployed server: the caller and the customer."""
    audience = url.removesuffix("/mcp")
    # Cloud Run checks the caller: this agent's own Google identity.
    headers = {"X-Serverless-Authorization":
               f"Bearer {id_token.fetch_id_token(Request(), audience)}"}
    # The server checks the customer: the token the chat front end stored.
    if customer := state.get("customer_token"):
        headers["Authorization"] = f"Bearer {customer}"
    return headers


def toolset(script: str, url_variable: str, tools: list[str]) -> McpToolset:
    """MCP tools for an agent: deployed if the URL is set, otherwise local."""
    if url := os.environ.get(url_variable):
        return McpToolset(
            connection_params=StreamableHTTPConnectionParams(url=url, timeout=10),
            tool_filter=tools,
            header_provider=lambda ctx: identity_headers(url, ctx.state))
    return McpToolset(
        connection_params=StdioConnectionParams(server_params=local_params(script),
                                                timeout=10),
        tool_filter=tools)                # only the tools this agent may see


async def call_tool(script: str, url_variable: str, tool: str, args: dict,
                    state) -> dict:
    """Call one MCP tool from code, with no model involved (steps 3 and 10)."""
    async def call(session: ClientSession) -> dict:
        await session.initialize()
        result = await session.call_tool(tool, args)
        return result.structured_content or json.loads(result.content[0].text)

    if url := os.environ.get(url_variable):
        async with httpx2.AsyncClient(headers=identity_headers(url, state)) as http, \
                streamable_http_client(url, http_client=http) as (read, write, *_), \
                ClientSession(read, write) as session:
            return await call(session)
    async with stdio_client(local_params(script)) as (read, write), \
            ClientSession(read, write) as session:
        return await call(session)
