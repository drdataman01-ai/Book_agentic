"""The review interface's server side: the only way a person's decision reaches the workflow.

In the deployment it runs behind Identity-Aware Proxy, which tells it who
the reviewer is. The browser sends only the decision form. This code
passes the verified identity to the workflow as temp:reviewer, a value
that lives for this one resumption and that the browser cannot set; the
form is passed on untouched, so anything else written into it, such as a
different reviewer's name or a smaller amount, is simply ignored by the
decision node.
"""
import json

from google.adk.runners import InMemoryRunner
from google.genai import types

APP = "invoice_agent"


class ReviewInterface:
    def __init__(self, workflow, user_id: str = "invoices"):
        self.runner = InMemoryRunner(agent=workflow, app_name=APP)
        self.user_id = user_id

    async def _run(self, session_id: str, content: types.Content, state_delta=None) -> list:
        events = []
        async for event in self.runner.run_async(user_id=self.user_id, session_id=session_id,
                                                 new_message=content, state_delta=state_delta):
            events.append(event)
        return events

    async def submit_invoice(self, pubsub_body: str) -> str:
        """Deliver one invoice, as the Pub/Sub trigger does. Returns the session ID."""
        session = await self.runner.session_service.create_session(app_name=APP, user_id=self.user_id)
        await self._run(session.id, types.Content(role="user", parts=[types.Part(text=pubsub_body)]))
        return session.id

    async def pending(self, session_id: str) -> dict | None:
        """The open request for input in this session, if the workflow is paused."""
        session = await self.runner.session_service.get_session(app_name=APP, user_id=self.user_id,
                                                                session_id=session_id)
        asked, answered = {}, set()
        for event in session.events:
            for part in event.content.parts if event.content else []:
                if part.function_call and part.function_call.name == "adk_request_input":
                    asked[part.function_call.id] = part.function_call.args
                if part.function_response and part.function_response.name == "adk_request_input":
                    answered.add(part.function_response.id)
        open_ids = [i for i in asked if i not in answered]
        return {"interrupt_id": open_ids[-1], **asked[open_ids[-1]]} if open_ids else None

    async def decide(self, verified_reviewer: str, session_id: str, form) -> dict:
        """Resume the paused workflow with a decision. `form` is whatever the browser sent."""
        request = await self.pending(session_id)
        if request is None:
            return {"status": "nothing pending"}
        result = json.dumps(form) if isinstance(form, dict) else str(form)
        content = types.Content(role="user", parts=[types.Part(function_response=types.FunctionResponse(
            id=request["interrupt_id"], name="adk_request_input", response={"result": result}))])
        events = await self._run(session_id, content, state_delta={"temp:reviewer": verified_reviewer})
        outputs = [e.output for e in events if getattr(e, "output", None)]
        still = await self.pending(session_id)
        return {"status": "still paused" if still else "finished",
                "waiting_for": still.get("message") if still else None,
                "last_output": outputs[-1] if outputs else None}
