"""Checklist template and daily instance generation (FR-23; UT-02).

A confirmed plan holds a reusable `checklist_template`; each day gets its own
`ChecklistInstance` built from it on first use, so completion state is per day and never
shared. WP6 (NUTRI-14) puts the "mark slot done" endpoint on top of `ensure_instance`.
"""

import uuid
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.diet_plan.schemas import ConfirmSlot
from app.models import ChecklistInstance, DietPlan


def build_template(slots: list[ConfirmSlot]) -> dict[str, Any]:
    """Template from the user's confirmed slots (AC-6): stable ids so instances can key on
    them even if a slot is renamed later."""
    return {
        "slots": [
            {
                "id": uuid.uuid4().hex,
                "name": slot.name,
                "time_hint": slot.time_hint,
                "items": list(slot.items),
            }
            for slot in slots
        ]
    }


def instance_for(plan: DietPlan, day: date) -> ChecklistInstance:
    """A fresh, unsaved instance for `day` with every template slot not done."""
    slots = (plan.checklist_template or {}).get("slots", [])
    return ChecklistInstance(
        id=uuid.uuid4(),
        plan_id=plan.id,
        date=day,
        slot_statuses={slot["id"]: {"done": False} for slot in slots},
    )


def ensure_instance(db: Session, plan: DietPlan, day: date) -> ChecklistInstance:
    """The plan's instance for `day`, creating it on first use (one per plan per day)."""
    existing = db.scalar(
        select(ChecklistInstance).where(
            ChecklistInstance.plan_id == plan.id, ChecklistInstance.date == day
        )
    )
    if existing is not None:
        return existing
    instance = instance_for(plan, day)
    db.add(instance)
    db.flush()
    return instance
