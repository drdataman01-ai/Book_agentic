"""A stand-in for the language model, so the whole lab runs with no API key.

ReaderModel plugs into ADK like any model. ADK, the agent, its tools, its
callbacks and the search index are all real; only the model's decisions are
made by this simple, deterministic reader:

  grounded mode   splits the question into its parts (at most three), calls
                  search_policies once for each part, picks the passage
                  sentence that covers most of each part's words, and cites
                  it as [DOC-ID §section]. If any part is not covered well
                  enough, it replies NO_SOURCE, as the instruction asks.
  sample mode     behaves as the sample's instruction invites: one search,
                  an answer from the best passage with no citation, and,
                  when nothing fits, an answer from "general knowledge".

The reader is much simpler than Gemini, so treat its numbers as a dry run of
the evaluation pipeline. The numbers that count come from
`python run_eval.py --model gemini` (Lab step 6).
"""
import re
from typing import AsyncGenerator

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types

from app.local_index import words

THRESHOLD = 0.6                      # share of a question's words a sentence must cover
QUESTION_WORDS = set(words("much many long soon often far get give take use need "
                           "happen allowed available want there yes"))
GENERAL_KNOWLEDGE = ("Most companies handle this through their standard HR policy; "
                     "a typical arrangement would apply to you.")


def parts_of(question: str) -> list[str]:
    """Split 'X? Also, Y?' into ['X?', 'Y?']."""
    pieces = [p.strip() for p in re.split(r"(?<=\?)\s+(?:Also,\s*)?", question) if p.strip()]
    return [p[0].upper() + p[1:] for p in pieces][:3]


def coverage(question: str, sentence: str) -> float:
    q = set(words(question)) - QUESTION_WORDS
    return len(q & set(words(sentence))) / len(q) if q else 0.0


def best_passage(question: str, passages: list[dict]):
    """The passage that covers the question best; ties go to the more specific policy."""
    def key(item):
        rank, p = item
        senior = "grade 7 and above" in p.get("title", "")
        return (round(coverage(question, p["text"]), 1), senior, -rank)
    passages = [p for p in passages if not p["text"].startswith("Purpose.")]  # states no rule
    if not passages:
        return None, 0.0
    rank, p = max(enumerate(passages), key=key)
    return p, coverage(question, p["text"])


class ReaderModel(BaseLlm):
    mode: str = "grounded"                     # "grounded" or "sample"
    tool_name: str = "search_policies"

    async def generate_content_async(self, llm_request: LlmRequest,
                                     stream: bool = False) -> AsyncGenerator[LlmResponse, None]:
        question, results = "", []
        for content in llm_request.contents:
            for part in content.parts or []:
                if content.role == "user" and part.text:
                    question, results = part.text, []      # a new question starts here
                elif part.function_response:
                    results.append(part.function_response.response or {})
        asks = parts_of(question) if self.mode == "grounded" else [question]
        if len(results) < len(asks):
            call = types.FunctionCall(name=self.tool_name, args={"query": asks[len(results)]})
            yield LlmResponse(content=types.Content(role="model", parts=[types.Part(function_call=call)]))
            return
        yield LlmResponse(content=types.Content(
            role="model", parts=[types.Part(text=self._answer(asks, results))]))

    def _answer(self, asks, results) -> str:
        sentences = []
        for ask, result in zip(asks, results):
            passage, score = best_passage(ask, result.get("passages", []))
            if "error" in result or passage is None or score < THRESHOLD:
                if self.mode == "grounded":
                    return "NO_SOURCE"
                sentences.append(GENERAL_KNOWLEDGE)
                continue
            if self.mode == "grounded":
                sentences.append(f"{passage['text']} [{passage['doc_id']} §{passage['section']}]")
            else:
                sentences.append(passage["text"])
        return " ".join(sentences)
