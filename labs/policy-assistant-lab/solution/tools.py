"""Profile loading and the permission-aware search tool (Listing 5.3).

This is the completed version of app/tools.py. Copy it over the skeleton
with `python use_solution.py` if you get stuck.
"""
from google.adk.agents.callback_context import CallbackContext
from google.adk.tools import ToolContext

from .directory import get_profile      # read-only call to the HR directory server
from .search_backend import search      # Agent Search query; returns passages

MAX_SEARCHES = 3


def load_profile(callback_context: CallbackContext) -> None:
    """before_agent_callback: store the signed-in employee's profile in state."""
    if "user:employee" not in callback_context.state:
        email = callback_context.state.get("user:verified_email")   # set at sign-in
        if not email:
            return                       # no verified identity: search_policies refuses
        try:
            callback_context.state["user:employee"] = get_profile(email)
        except LookupError:
            return                       # unknown employee: search_policies refuses


def build_filter(emp: dict) -> str:
    countries = f'"{emp["country"]}", "GLOBAL"'
    audiences = '"all", "managers"' if emp["is_manager"] else '"all"'
    bands = '"all", "g7plus"' if emp["grade"] >= 7 else '"all"'
    return (f"country: ANY({countries}) AND audience: ANY({audiences}) "
            f"AND grade_band: ANY({bands})")


def search_policies(query: str, tool_context: ToolContext) -> dict:
    """Search the Alder & Finch policies that apply to the current employee.

    Args:
        query: A short search query, e.g. "annual leave carry over".

    Returns:
        A dict with 'passages': each has doc_id, section, version,
        effective_from and text. Or a dict with 'error'.
    """
    emp = tool_context.state.get("user:employee")
    if not emp:                                   # fail closed
        return {"error": "No employee profile; search is not allowed."}
    used = tool_context.state.get("temp:searches", 0)
    if used >= MAX_SEARCHES:
        return {"error": "Search limit reached. Answer or reply NO_SOURCE."}
    tool_context.state["temp:searches"] = used + 1

    try:
        passages = search(query, filter=build_filter(emp), top_k=5)
    except Exception as exc:                      # fail closed: never retry unfiltered
        return {"error": f"Search failed ({type(exc).__name__}); reply NO_SOURCE."}
    seen = tool_context.state.get("temp:retrieved", [])
    tool_context.state["temp:retrieved"] = seen + [p["doc_id"] for p in passages]
    return {"passages": passages}
