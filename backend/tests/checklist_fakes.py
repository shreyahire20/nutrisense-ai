"""Shared helpers for the WP6 API tests (specs/NUTRI-14.md)."""

import uuid
from datetime import UTC, datetime

from app.models import DietPlan, FoodItem, MealLog
from app.models.enums import MealSource, MealStatus

ANA = {"email": "ana@example.com", "password": "correct horse", "name": "Ana"}
BEN = {"email": "ben@example.com", "password": "correct horse", "name": "Ben"}

BREAKFAST_SLOT = "slot-breakfast"
LUNCH_SLOT = "slot-lunch"

TEMPLATE = {
    "slots": [
        {
            "id": BREAKFAST_SLOT,
            "name": "Breakfast",
            "time_hint": "7:30",
            "items": ["oats 60 g", "skimmed milk"],
        },
        {"id": LUNCH_SLOT, "name": "Lunch", "time_hint": "13:00", "items": ["grilled chicken"]},
    ]
}


def signup(api, payload) -> dict[str, str]:
    token = api.post("/api/v1/auth/signup", json=payload).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def user_id(api, headers) -> uuid.UUID:
    return uuid.UUID(api.get("/api/v1/auth/me", headers=headers).json()["id"])


def make_plan(db_session, owner_id: uuid.UUID, template: dict | None = None) -> DietPlan:
    """A confirmed plan owned by `owner_id`, as /diet_plan/confirm would have left it."""
    plan = DietPlan(
        id=uuid.uuid4(),
        user_id=owner_id,
        created_by=owner_id,
        source_file="plan.pdf",
        restrictions=[],
        daily_targets={"targets": []},
        checklist_template=template if template is not None else TEMPLATE,
        confirmed=True,
        confirmed_at=datetime.now(UTC),
    )
    db_session.add(plan)
    db_session.commit()
    return plan


def make_meal(
    db_session,
    owner_id: uuid.UUID,
    logged_at: datetime,
    nutrition: dict | None = None,
    status: MealStatus = MealStatus.confirmed,
) -> MealLog:
    """A meal as /meal_photo/confirm would have left it."""
    meal = MealLog(
        id=uuid.uuid4(),
        user_id=owner_id,
        created_by=owner_id,
        source=MealSource.photo,
        status=status,
        image_ref="photo.jpg",
        logged_at=logged_at,
        confirmed_at=logged_at if status is MealStatus.confirmed else None,
        total_nutrition=nutrition,
    )
    meal.items.append(
        FoodItem(
            id=uuid.uuid4(),
            label="oats",
            confidence=0.9,
            portion={"size": "medium", "multiplier": 1.0},
            nutrition=nutrition,
            food_db_ref="usda:123" if nutrition else None,
        )
    )
    db_session.add(meal)
    db_session.commit()
    return meal
