"""Profile loading and the permission-aware search tool (Listing 5.3).

LAB STEP 4: complete build_filter and search_policies, then run
    python -m pytest tests/test_tools.py -q
The completed version is in solution/tools.py (`python use_solution.py`).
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
    """Return the Agent Search filter for this employee.

    TODO: build three conditions joined by AND, in exactly this form:
        country: ANY("<country>", "GLOBAL")
        audience: ANY("all")              or ANY("all", "managers") for managers
        grade_band: ANY("all")            or ANY("all", "g7plus") from grade 7 up
    """
    raise NotImplementedError("Lab step 4: complete build_filter")


def search_policies(query: str, tool_context: ToolContext) -> dict:
    """Search the Alder & Finch policies that apply to the current employee.

    Args:
        query: A short search query, e.g. "annual leave carry over".

    Returns:
        A dict with 'passages': each has doc_id, section, version,
        effective_from and text. Or a dict with 'error'.
    """
    # TODO 1  Fail closed: if tool_context.state has no "user:employee",
    #         return {"error": ...} without searching.
    # TODO 2  Count searches in "temp:searches"; refuse after MAX_SEARCHES.
    # TODO 3  Call search(query, filter=build_filter(emp), top_k=5). If it
    #         raises, return an error: never search again without the filter.
    # TODO 4  Append the returned doc_ids to "temp:retrieved", for the
    #         citation check and the evaluation.
    # TODO 5  Return {"passages": passages}.
    raise NotImplementedError("Lab step 4: complete search_policies")
