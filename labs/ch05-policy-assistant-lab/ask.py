"""Ask the policy assistant a question as one of the synthetic employees.

    python ask.py "How many days of annual leave do I get?"
    python ask.py --as de.grade4@alderfinch.example "How many days of annual leave do I get?"
    python ask.py --design sample "How are performance ratings calibrated?"
    python ask.py --model gemini "Can I carry over leave? Also, is there an exception this year?"

This plays the part of the intranet front end. It puts the verified e-mail
into the session (as Identity-Aware Proxy would), shows every search, and,
when the assistant offers an HR ticket, asks you to confirm before it calls
the ticketing server's create_ticket tool (steps 5 and 6 of Table 5.3).
"""
import argparse
import asyncio
import json
import logging
import os
import sys
from pathlib import Path

from google.adk.runners import InMemoryRunner
from google.genai import types
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from app.guards import OFFER
from run_eval import make_agent

LAB = Path(__file__).resolve().parent


async def create_ticket(args: dict) -> dict:
    """Step 6, in code: called only after the employee confirms."""
    params = StdioServerParameters(command=sys.executable,
                                   args=[str(LAB / "hr_ticket_server.py"), "--stdio"])
    async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        result = await session.call_tool("create_ticket", args)
        return result.structured_content or json.loads(result.content[0].text)


async def main(args) -> None:
    logging.getLogger("google_adk").setLevel(logging.ERROR)
    if args.model == "gemini":
        from dotenv import load_dotenv
        load_dotenv(LAB / "app" / ".env")
    runner = InMemoryRunner(agent=make_agent(args.design, args.model), app_name="policy_cli")
    session = await runner.session_service.create_session(
        app_name="policy_cli", user_id=args.email, state={"user:verified_email": args.email})
    message = types.Content(role="user", parts=[types.Part(text=args.question)])
    found, answer = [], ""
    async for event in runner.run_async(user_id=args.email, session_id=session.id,
                                        new_message=message):
        for part in event.content.parts if event.content else []:
            if part.function_call:
                print(f"  search: {part.function_call.args.get('query')!r}")
            elif part.function_response:
                response = part.function_response.response or {}
                if "error" in response:
                    print(f"  refused: {response['error']}")
                for p in response.get("passages", []):
                    found.append(p["doc_id"])
                    print(f"    {p['doc_id']} §{p['section']}: {p['text'][:70]}")
            elif part.text:
                answer = part.text
    print(f"\n{answer}\n")
    if answer == OFFER:
        if args.yes or input("Open an HR ticket? [y/N] ").strip().lower() == "y":
            ticket = await create_ticket({"conversation_id": session.id,
                                          "employee_email": args.email,
                                          "question": args.question,
                                          "found": sorted(set(found))})
            print(f"Ticket {ticket['ticket_id']} opened; HR responds within "
                  f"{ticket['respond_within']}.")
        else:
            print("No ticket opened.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("question")
    parser.add_argument("--as", dest="email",
                        default=os.environ.get("AF_DEV_EMAIL", "uk.grade4@alderfinch.example"))
    parser.add_argument("--design", choices=["grounded", "sample"], default="grounded")
    parser.add_argument("--model", choices=["offline", "gemini"], default="offline")
    parser.add_argument("--yes", action="store_true", help="confirm the ticket without asking")
    asyncio.run(main(parser.parse_args()))
