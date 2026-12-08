"""Request/response models for the Quick-Tap Service (specs/NUTRI-14.md AC-4, AC-5, AC-6)."""

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from app.models.enums import LinkedEntityType
from app.quick_tap.catalogue import Trigger


class OptionOut(BaseModel):
    value: str
    label: str


class QuestionOut(BaseModel):
    """A question as the SPA renders it: a prompt and buttons. No free-text field (NFR-09)."""

    id: str
    trigger: Trigger
    prompt: str
    options: list[OptionOut]


class QuestionsOut(BaseModel):
    questions: list[QuestionOut]


class NextQuestionOut(BaseModel):
    """`None` once this triggering event has been answered — at most one per event (FR-25)."""

    question: QuestionOut | None


class ResponseCreate(BaseModel):
    question_id: str = Field(min_length=1)
    option_value: str = Field(min_length=1)
    linked_entity_type: LinkedEntityType
    linked_entity_id: uuid.UUID


class ResponseOut(BaseModel):
    id: uuid.UUID
    question_id: str
    response: dict[str, Any]
    linked_entity_type: LinkedEntityType | None
    linked_entity_id: uuid.UUID | None
    created_at: datetime


class ResponsesOut(BaseModel):
    responses: list[ResponseOut]
