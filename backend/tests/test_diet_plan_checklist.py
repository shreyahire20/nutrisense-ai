"""UT-02 – verifies AC-8 of specs/NUTRI-13.md (FR-23, FR-24 prep): daily checklist generation
for two consecutive dates yields exactly one instance per day with the template's slots and
independent completion state."""

import uuid
from datetime import date

from sqlalchemy import func, select

from app.diet_plan.checklist import build_template, ensure_instance, instance_for
from app.diet_plan.schemas import ConfirmSlot
from app.models import ChecklistInstance, DietPlan, User

SLOTS = [
    ConfirmSlot(name="Breakfast", time_hint="7:30", items=["oats 60 g", "1 banana"]),
    ConfirmSlot(name="Lunch", items=["grilled chicken 150 g"]),
    ConfirmSlot(name="Water", items=[]),
]


def test_build_template_one_slot_per_submitted_slot():
    """AC-6: the template mirrors the edited slots, each with a stable id."""
    template = build_template(SLOTS)
    slots = template["slots"]
    assert [s["name"] for s in slots] == ["Breakfast", "Lunch", "Water"]
    assert slots[0] == {
        "id": slots[0]["id"],
        "name": "Breakfast",
        "time_hint": "7:30",
        "items": ["oats 60 g", "1 banana"],
    }
    assert slots[1]["time_hint"] is None and slots[2]["items"] == []
    assert len({s["id"] for s in slots}) == 3


def _plan(template: dict | None = None) -> DietPlan:
    return DietPlan(
        id=uuid.uuid4(),
        user_id=uuid.uuid4(),
        created_by=uuid.uuid4(),
        confirmed=True,
        checklist_template=build_template(SLOTS) if template is None else template,
    )


def test_instance_for_has_one_status_per_slot():
    """UT-02 / AC-8: an unsaved instance with every slot not done."""
    plan = _plan()
    instance = instance_for(plan, date(2026, 9, 22))
    assert instance.plan_id == plan.id and instance.date == date(2026, 9, 22)
    slot_ids = [s["id"] for s in plan.checklist_template["slots"]]
    assert instance.slot_statuses == {sid: {"done": False} for sid in slot_ids}


def test_instance_for_empty_template():
    assert instance_for(_plan(template={"slots": []}), date(2026, 9, 22)).slot_statuses == {}


def _saved_plan(db_session) -> DietPlan:
    user = User(id=uuid.uuid4(), email=f"{uuid.uuid4().hex}@example.com", password_hash="x")
    db_session.add(user)
    db_session.flush()
    plan = DietPlan(
        id=uuid.uuid4(),
        user_id=user.id,
        created_by=user.id,
        confirmed=True,
        checklist_template=build_template(SLOTS),
    )
    db_session.add(plan)
    db_session.flush()
    return plan


def test_ensure_instance_two_consecutive_dates_independent(db_session):
    """UT-02 / AC-8: two dates -> two rows; marking one done leaves the other untouched."""
    plan = _saved_plan(db_session)
    monday = ensure_instance(db_session, plan, date(2026, 9, 21))
    tuesday = ensure_instance(db_session, plan, date(2026, 9, 22))
    assert monday.id != tuesday.id
    first_slot = plan.checklist_template["slots"][0]["id"]
    monday.slot_statuses = {**monday.slot_statuses, first_slot: {"done": True}}
    db_session.flush()
    db_session.expire_all()
    again = ensure_instance(db_session, plan, date(2026, 9, 22))
    assert again.slot_statuses[first_slot] == {"done": False}
    assert ensure_instance(db_session, plan, date(2026, 9, 21)).slot_statuses[first_slot] == {
        "done": True
    }
    count = db_session.scalar(
        select(func.count())
        .select_from(ChecklistInstance)
        .where(ChecklistInstance.plan_id == plan.id)
    )
    assert count == 2


def test_ensure_instance_same_date_idempotent(db_session):
    """UT-02 / AC-8: asking twice for the same day returns the same row, never a second."""
    plan = _saved_plan(db_session)
    first = ensure_instance(db_session, plan, date(2026, 9, 22))
    second = ensure_instance(db_session, plan, date(2026, 9, 22))
    assert first.id == second.id
    count = db_session.scalar(
        select(func.count())
        .select_from(ChecklistInstance)
        .where(ChecklistInstance.plan_id == plan.id)
    )
    assert count == 1
