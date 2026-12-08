"""Request/response models for Checklist & Log (specs/NUTRI-14.md AC-1, AC-2, AC-7, AC-8)."""

import uuid
from datetime import date, datetime

from pydantic import BaseModel

from app.checklist_log.summary import Period
from app.meal_photo.portion import Nutrition
from app.meal_photo.schemas import MealLogOut


class ChecklistSlotOut(BaseModel):
    """One slot of the day's checklist. `done_by`/`done_at` are the audit trail (NFR-14)."""

    id: str
    name: str
    time_hint: str | None
    items: list[str]
    done: bool
    done_at: datetime | None
    done_by: uuid.UUID | None


class ChecklistOut(BaseModel):
    id: uuid.UUID
    plan_id: uuid.UUID
    date: date
    slots: list[ChecklistSlotOut]


class SlotTickRequest(BaseModel):
    done: bool


class MealHistoryOut(BaseModel):
    date: date
    meals: list[MealLogOut]


class DayTotalsOut(BaseModel):
    date: date
    totals: Nutrition
    meal_count: int


class SummaryOut(BaseModel):
    period: Period
    start: date
    end: date
    totals: Nutrition
    meal_count: int
    days: list[DayTotalsOut]
