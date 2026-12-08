"""Request/response models for the Diet Plan Parser (specs/NUTRI-13.md AC-2, AC-6, AC-9)."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from app.common.confidence import ConfidenceBand
from app.integrations.gemini import RestrictionKind

# ---- extract: every AI-derived value carries a confidence and a band (NFR-05) ----


class ExtractedItemOut(BaseModel):
    id: str
    text: str
    confidence: float = Field(ge=0, le=1)
    confidence_band: ConfidenceBand


class ExtractedSlotOut(BaseModel):
    id: str
    name: str
    time_hint: str | None
    items: list[ExtractedItemOut]
    confidence: float = Field(ge=0, le=1)
    confidence_band: ConfidenceBand


class ExtractedTargetOut(BaseModel):
    id: str
    name: str
    value: float
    unit: str
    confidence: float = Field(ge=0, le=1)
    confidence_band: ConfidenceBand


class ExtractedRestrictionOut(BaseModel):
    id: str
    text: str
    kind: RestrictionKind
    confidence: float = Field(ge=0, le=1)
    confidence_band: ConfidenceBand


class ExtractResponse(BaseModel):
    file_ref: str
    source: Literal["text", "scanned"]
    extraction_ms: int
    meal_slots: list[ExtractedSlotOut]
    targets: list[ExtractedTargetOut]
    restrictions: list[ExtractedRestrictionOut]
    warnings: list[str]


# ---- confirm: the user's edited rules, not the raw extraction (FR-22) ----


class ConfirmSlot(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    time_hint: str | None = Field(default=None, max_length=40)
    items: list[str] = Field(default_factory=list)


class ConfirmTarget(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    value: float = Field(ge=0)
    unit: str = Field(default="", max_length=20)


class ConfirmRestriction(BaseModel):
    text: str = Field(min_length=1, max_length=200)
    kind: RestrictionKind = RestrictionKind.other


class ConfirmRequest(BaseModel):
    file_ref: str = Field(min_length=1)
    meal_slots: list[ConfirmSlot]
    targets: list[ConfirmTarget] = Field(default_factory=list)
    restrictions: list[ConfirmRestriction] = Field(default_factory=list)

    @field_validator("meal_slots")
    @classmethod
    def _at_least_one_slot(cls, slots: list[ConfirmSlot]) -> list[ConfirmSlot]:
        if not slots:
            raise ValueError("Add at least one meal slot")  # NFR-10: human-readable
        return slots


class DietPlanOut(BaseModel):
    id: uuid.UUID
    source_file: str | None
    confirmed: bool
    confirmed_at: datetime | None
    restrictions: list[Any]
    daily_targets: dict[str, Any] | None
    checklist_template: dict[str, Any] | None
