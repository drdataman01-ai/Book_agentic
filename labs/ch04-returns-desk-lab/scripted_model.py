"""A stand-in for a language model that replies from a fixed script.

It lets you run the real agent, its callbacks and its MCP servers on your
own computer with no model, no API key and no cost. Each step of the script
is either a tool call, written as ("tool_name", {arguments}), or plain text.
"""
from typing import AsyncGenerator

from google.adk.models.base_llm import BaseLlm
from google.adk.models.llm_request import LlmRequest
from google.adk.models.llm_response import LlmResponse
from google.genai import types
from pydantic import PrivateAttr


class ScriptedModel(BaseLlm):
    script: list
    _step: int = PrivateAttr(default=0)

    async def generate_content_async(
            self, llm_request: LlmRequest, stream: bool = False
    ) -> AsyncGenerator[LlmResponse, None]:
        reply = self.script[self._step]
        self._step += 1
        if isinstance(reply, tuple):
            name, args = reply
            part = types.Part(function_call=types.FunctionCall(name=name, args=args))
        else:
            part = types.Part(text=reply)
        yield LlmResponse(content=types.Content(role="model", parts=[part]))
