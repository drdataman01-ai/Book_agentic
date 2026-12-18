"""Check that a deployed MCP server refuses a call that has no customer token.

Start an authenticated proxy to the server first, so that Cloud Run admits you:

    gcloud run services proxy cymbal-crm --region=$REGION --port=8081
    python check_deployed.py http://localhost:8081/mcp

The proxy proves who is calling; no customer token is sent, so the server
must refuse the tool call.
"""
import asyncio
import sys

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def main(url: str) -> None:
    async with streamable_http_client(url) as (read, write, *_), \
            ClientSession(read, write) as session:
        await session.initialize()
        tools = await session.list_tools()
        print("Tools offered:", [t.name for t in tools.tools])
        result = await session.call_tool("get_open_cases", {})
        if result.is_error:
            print("Refused, as it should be:", result.content[0].text)
        else:
            print("WARNING: the server answered without a customer token:",
                  result.structured_content)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1]))
