"""Request/response models for the meal-photo endpoints (specs/NUTRI-11.md AC-2, AC-6)."""

import uuid
from datetime import datetime
from typing import TYPE_CHECKING

from pydantic import BaseModel, Field

from app.meal_photo.confidence import ConfidenceBand
from app.meal_photo.portion import Nutrition, PortionSize
from app.nutrition_lookup.service import LookupStatus

if TYPE_CHECKING:
    from app.models import FoodItem


class AnalyzedItem(BaseModel):
    """One detected food as shown on the review screen (FR-06, FR-07, NFR-05)."""

    id: str
    label: str
    confidence: float = Field(ge=0, le=1)
    confidence_band: ConfidenceBand
    portion_size: PortionSize
    alternatives: list[str]
    selected: bool


class AnalyzeResponse(BaseModel):
    image_ref: str
    analysis_ms: int
    items: list[AnalyzedItem]


class ConfirmItem(BaseModel):
    """What the user confirmed: the corrected label and tapped portion (FR-08, FR-09)."""

    label: str = Field(min_length=1, max_length=120)
    confidence: float | None = Field(default=None, ge=0, le=1)
    portion_size: PortionSize


class ConfirmRequest(BaseModel):
    image_ref: str = Field(min_length=1)
    items: list[ConfirmItem] = Field(min_length=1)
    logged_at: datetime | None = None


class FoodItemOut(BaseModel):
    id: uuid.UUID
    label: str
    confidence: float | None
    portion: dict
    nutrition: Nutrition | None
    food_db_ref: str | None
    # "found": nutrition traces to food_db_ref; "not_found": database has no such food;
    # "unavailable": database could not be reached when the meal was confirmed (FR-10, NFR-10)
    nutrition_status: LookupStatus

    @classmethod
    def from_stored(cls, item: "FoodItem", status: LookupStatus | None = None) -> "FoodItemOut":
        """A stored item as the API returns it. Confirm knows the lookup's real outcome and
        passes `status`; a meal read back later (history, FR-27) derives it from whether a
        food-database record was recorded – "unavailable" belongs to the confirmation moment
        and is not reconstructed."""
        return cls(
            id=item.id,
            label=item.label,
            confidence=item.confidence,
            portion=item.portion,
            nutrition=item.nutrition,
            food_db_ref=item.food_db_ref,
            nutrition_status=status or ("found" if item.food_db_ref else "not_found"),
        )


class MealLogOut(BaseModel):
    id: uuid.UUID
    source: str
    status: str
    image_ref: str | None
    logged_at: datetime
    confirmed_at: datetime | None
    total_nutrition: Nutrition | None
    items: list[FoodItemOut]
    # Time spent in nutrition lookups for this confirmation (PF-02 / NFR-02)
    lookup_ms: int = 0
    # Human-readable note when some items could not be looked up (NFR-10)
    message: str | None = None
