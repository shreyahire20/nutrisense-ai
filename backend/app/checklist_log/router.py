"""Checklist & Log endpoints (CONTEXT.md §7): today's checklist, tap-to-complete, meal history
and the nutrition dashboard.

The checklist is derived from the caller's active plan — the most recently confirmed one, the
rule `/diet_plan/active` established in NUTRI-13 — and generated one instance per day by
`app.diet_plan.checklist.ensure_instance` (FR-23). Ticking never touches the plan template, so
the user's confirmed plan stays exactly as they confirmed it (NFR-04). See specs/NUTRI-14.md.
"""

from datetime import UTC, date, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from app.auth.dependencies import CurrentUser
from app.checklist_log import summary as summary_service
from app.checklist_log.schemas import (
    ChecklistOut,
    ChecklistSlotOut,
    DayTotalsOut,
    MealHistoryOut,
    SlotTickRequest,
    SummaryOut,
)
from app.checklist_log.summary import Period
from app.db import get_db
from app.diet_plan.checklist import ensure_instance
from app.meal_photo.portion import Nutrition
from app.meal_photo.schemas import FoodItemOut, MealLogOut
from app.models import ChecklistInstance, DietPlan, MealLog
from app.models.enums import MealStatus

router = APIRouter(prefix="/api/v1/checklist_log", tags=["checklist_log"])

NO_ACTIVE_PLAN = "No active diet plan yet. Upload a diet plan to get your daily checklist."
UNKNOWN_SLOT = "That checklist item is no longer part of your plan."


def _active_plan(db: Session, user_id: Any) -> DietPlan:
    plan = db.scalar(
        select(DietPlan)
        .where(DietPlan.user_id == user_id, DietPlan.confirmed.is_(True))
        .order_by(DietPlan.confirmed_at.desc())
        .limit(1)
    )
    if plan is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, NO_ACTIVE_PLAN)
    return plan


def _checklist_out(plan: DietPlan, instance: ChecklistInstance) -> ChecklistOut:
    """Join the plan's template (names, items) with the day's statuses (done, audit fields)."""
    statuses = instance.slot_statuses or {}
    slots = []
    for slot in (plan.checklist_template or {}).get("slots", []):
        state = statuses.get(slot["id"], {})
        slots.append(
            ChecklistSlotOut(
                id=slot["id"],
                name=slot["name"],
                time_hint=slot.get("time_hint"),
                items=list(slot.get("items", [])),
                done=bool(state.get("done")),
                done_at=state.get("done_at"),
                done_by=state.get("done_by"),
            )
        )
    return ChecklistOut(id=instance.id, plan_id=plan.id, date=instance.date, slots=slots)


@router.get("/checklist", response_model=ChecklistOut)
def get_checklist(
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    day: Annotated[date | None, Query(alias="date")] = None,
) -> ChecklistOut:
    """FR-23, FR-24: the active plan's checklist for `date` (today by default), created on
    first use so exactly one instance exists per plan per day (UT-02)."""
    plan = _active_plan(db, user.id)
    instance = ensure_instance(db, plan, day or datetime.now(UTC).date())
    db.commit()
    db.refresh(instance)
    return _checklist_out(plan, instance)


@router.post("/checklist/{day}/slots/{slot_id}", response_model=ChecklistOut)
def tick_slot(
    day: date,
    slot_id: str,
    payload: SlotTickRequest,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> ChecklistOut:
    """FR-24, NFR-14: mark one slot done (or not) for `day`, recording who tapped it and when.

    The status lives on that day's instance alone, so yesterday's ticks and tomorrow's blank
    checklist are untouched.
    """
    plan = _active_plan(db, user.id)
    template_slots = {slot["id"] for slot in (plan.checklist_template or {}).get("slots", [])}
    if slot_id not in template_slots:
        raise HTTPException(status.HTTP_404_NOT_FOUND, UNKNOWN_SLOT)

    instance = ensure_instance(db, plan, day)
    statuses = dict(instance.slot_statuses or {})
    statuses[slot_id] = (
        {"done": True, "done_at": datetime.now(UTC).isoformat(), "done_by": str(user.id)}
        if payload.done
        else {"done": False, "done_at": None, "done_by": None}
    )
    instance.slot_statuses = statuses
    flag_modified(instance, "slot_statuses")
    db.commit()
    db.refresh(instance)
    return _checklist_out(plan, instance)


def _meal_out(meal: MealLog) -> MealLogOut:
    return MealLogOut(
        id=meal.id,
        source=meal.source.value,
        status=meal.status.value,
        image_ref=meal.image_ref,
        logged_at=meal.logged_at,
        confirmed_at=meal.confirmed_at,
        total_nutrition=meal.total_nutrition,
        items=[FoodItemOut.from_stored(item) for item in meal.items],
    )


def _confirmed_meals_between(db: Session, user_id: Any, start: date, end: date) -> list[MealLog]:
    """The caller's confirmed meals logged within [start, end], newest first (UTC days)."""
    first = datetime.combine(start, datetime.min.time(), tzinfo=UTC)
    after_last = datetime.combine(end, datetime.min.time(), tzinfo=UTC).replace(
        hour=23, minute=59, second=59, microsecond=999999
    )
    return list(
        db.scalars(
            select(MealLog)
            .where(
                MealLog.user_id == user_id,
                MealLog.status == MealStatus.confirmed,
                MealLog.logged_at >= first,
                MealLog.logged_at <= after_last,
            )
            .order_by(MealLog.logged_at.desc())
        )
    )


@router.get("/meals", response_model=MealHistoryOut)
def meal_history(
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    day: Annotated[date | None, Query(alias="date")] = None,
) -> MealHistoryOut:
    """FR-27: the caller's confirmed meals for one date, newest first. Only confirmed meals
    count as logged (NFR-04), and the query is scoped to the caller (SC-01)."""
    target = day or datetime.now(UTC).date()
    meals = _confirmed_meals_between(db, user.id, target, target)
    return MealHistoryOut(date=target, meals=[_meal_out(meal) for meal in meals])


@router.get("/summary", response_model=SummaryOut)
def nutrition_summary(
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    period: Period = "day",
    day: Annotated[date | None, Query(alias="date")] = None,
) -> SummaryOut:
    """FR-28: calorie and macro totals for the day or ISO week containing `date`, summed from
    the meals' stored nutrition so every number still traces to a food-database record."""
    target = day or datetime.now(UTC).date()
    start, end = summary_service.period_range(period, target)
    meals = _confirmed_meals_between(db, user.id, start, end)
    result = summary_service.summarize(
        period,
        target,
        [
            (
                meal.logged_at.astimezone(UTC).date(),
                Nutrition(**meal.total_nutrition) if meal.total_nutrition else None,
            )
            for meal in meals
        ],
    )
    return SummaryOut(
        period=result.period,
        start=result.start,
        end=result.end,
        totals=result.totals,
        meal_count=result.meal_count,
        days=[
            DayTotalsOut(date=entry.date, totals=entry.totals, meal_count=entry.meal_count)
            for entry in result.days
        ],
    )
