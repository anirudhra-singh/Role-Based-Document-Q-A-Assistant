import uuid

from pydantic import BaseModel


class Citation(BaseModel):
    document_id: uuid.UUID
    document_title: str
    page_number: int | None  

class Answer(BaseModel):
    """The public result: this is what the chat endpoint will return."""

    answer: str
    citations: list[Citation]
    answered: bool


class ModelAnswer(BaseModel):
    """What the model is asked to return.

    A plain model (no extra="forbid"): the provider's schema format supports only a subset of
    JSON Schema. We validate the result again in our own code.
    """

    can_answer: bool
    answer: str
    source_numbers: list[int]
