import uuid
from datetime import datetime

from pydantic import BaseModel


class Citation(BaseModel):
    document_id: uuid.UUID
    document_title: str
    page_number: int | None  


class Proposal(BaseModel):
    action_id: uuid.UUID
    kind: str
    title: str
    description: str
    expires_at: datetime

# public result: this is what the chat endpoint returns
class Answer(BaseModel):
    answer: str
    citations: list[Citation]
    answered: bool
    proposal: Proposal | None = None

# Expected output kept loose for provider schema limits and re-validated in code.
class ModelAnswer(BaseModel):
    can_answer: bool
    answer: str
    source_numbers: list[int]