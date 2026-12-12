"""Step 2's output: the request form that one model call fills in."""
from typing import Literal

from pydantic import BaseModel, Field


class Item(BaseModel):
    description: str = Field(description="The item in the customer's words.")
    what_happened: str = Field(description="What the customer says happened to it.")
    wants: Literal["return", "refund", "status", "other"]


class RequestForm(BaseModel):
    request_type: Literal["return_or_refund", "order_status", "complaint",
                          "wants_person", "other"]
    order_number: str | None = Field(
        description="As the customer wrote it, or null if not given.")
    items: list[Item] = Field(default_factory=list, max_length=10)
    follow_up_question: str | None = Field(
        description="One short question to ask if the order number is missing.")
