"""Lab step 4: the citation guardrail."""
from google.adk.models import LlmResponse
from google.genai import types

from app.guards import OFFER, citation_check


def response(text=None, call=None):
    part = types.Part(text=text) if text is not None else types.Part(
        function_call=types.FunctionCall(name=call, args={}))
    return LlmResponse(content=types.Content(role="model", parts=[part]))


def text_of(r):
    return r.content.parts[0].text


def test_keeps_an_answer_whose_citations_were_retrieved(ctx):
    c = ctx({"temp:retrieved": ["UK-LEAVE-v7"]})
    assert citation_check(c, response("25 days [UK-LEAVE-v7 §2.1]")) is None


def test_replaces_an_uncited_answer(ctx):
    c = ctx({"temp:retrieved": ["UK-LEAVE-v7"]})
    assert text_of(citation_check(c, response("You get 25 days."))) == OFFER
    assert c.state["temp:offer_ticket"] is True


def test_replaces_a_citation_of_a_document_not_retrieved(ctx):
    c = ctx({"temp:retrieved": ["UK-LEAVE-v7"]})
    out = citation_check(c, response("25 days [UK-LEAVE-v7 §2.1], 30 in Germany [DE-LEAVE-v7 §2.1]"))
    assert text_of(out) == OFFER


def test_replaces_no_source(ctx):
    assert text_of(citation_check(ctx({"temp:retrieved": []}), response("NO_SOURCE"))) == OFFER


def test_leaves_tool_calls_alone(ctx):
    assert citation_check(ctx(), response(call="search_policies")) is None


def test_the_books_example_citations():
    from app.guards import CITE
    text = ("UK employees receive 25 days of annual leave plus bank holidays "
            "[UK-LEAVE-v7 §2.1]. Up to 5 days may be carried over [UK-LEAVE-v7 §4.3] "
            "with your manager's approval [GLOBAL-YEAREND-v2 §1].")
    assert sorted(set(CITE.findall(text))) == ["GLOBAL-YEAREND-v2", "UK-LEAVE-v7"]
