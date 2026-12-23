import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.answer_schemas import Answer, Citation


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=300)
    session_id: uuid.UUID | None = None  # omit to start a new chat

    @field_validator("question")
    @classmethod
    def not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("question cannot be blank")
        return value


class AskResponse(Answer):
    session_id: uuid.UUID


class SessionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime


class TurnOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    question: str
    answer: str
    answered: bool
    citations: list[Citation]
    created_at: datetime

class FeedbackRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    turn_id: uuid.UUID
    rating: Literal[-1, 1]  # 1 = helpful, -1 = not helpful
    comment: str | None = Field(default=None, max_length=500)

    @field_validator("comment")
    @classmethod
    def clean_comment(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class FeedbackOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    turn_id: uuid.UUID
    rating: int
    comment: str | None
    updated_at: datetime