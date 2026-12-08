"""IT-05 – verifies AC-1 – AC-4 of specs/NUTRI-15.md (NFR-12): a user can delete an upload and
everything derived from it. After deletion the file is gone from storage, the rows are gone from
the database, and history no longer exposes the entry."""

import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.config import get_settings
from app.models import ChecklistInstance, DietPlan, FoodItem, MealLog, QuickTapResponse
from app.models.enums import LinkedEntityType
from tests.checklist_fakes import ANA, BEN, make_meal, make_plan, signup, user_id

LOGGED_AT = datetime(2026, 9, 21, 12, 0, tzinfo=UTC)
NUTRITION = {"calories": 320.0, "protein_g": 12.5, "carbs_g": 48.0, "fat_g": 7.5}

pytestmark = pytest.mark.regression


@pytest.fixture
def uploads(tmp_path, monkeypatch) -> Path:
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


@pytest.fixture
def ana(client, uploads):
    return signup(client, ANA)


def count(db_session, model) -> int:
    return db_session.scalar(select(func.count()).select_from(model))


def stored_photo(uploads: Path, owner: uuid.UUID) -> str:
    """A photo on disk exactly as meal_photo.storage would have written it."""
    from app.meal_photo import storage

    return storage.save_photo(uploads, owner, b"\xff\xd8\xff-jpeg-bytes", "image/jpeg")


def stored_pdf(uploads: Path, owner: uuid.UUID) -> str:
    from app.diet_plan import storage

    return storage.save_pdf(uploads, owner, b"%PDF-1.4 plan")


# ---- Meals (AC-1) ----


def test_deleting_a_meal_removes_the_meal_its_items_and_its_photo(client, ana, uploads, db_session):
    """IT-05 / AC-1, NFR-12: the upload and its derived rows are gone."""
    owner = user_id(client, ana)
    image_ref = stored_photo(uploads, owner)
    meal = make_meal(db_session, owner, LOGGED_AT, NUTRITION)
    meal.image_ref = image_ref
    db_session.commit()
    assert (uploads / image_ref).is_file()

    response = client.delete(f"/api/v1/meal_photo/meals/{meal.id}", headers=ana)

    assert response.status_code == 204, response.text
    assert count(db_session, MealLog) == 0
    assert count(db_session, FoodItem) == 0
    assert not (uploads / image_ref).exists()


def test_a_deleted_meal_is_gone_from_history(client, ana, uploads, db_session):
    """IT-05 / AC-4, NFR-12: history no longer exposes it."""
    owner = user_id(client, ana)
    meal = make_meal(db_session, owner, LOGGED_AT, NUTRITION)
    assert client.get("/api/v1/checklist_log/meals?date=2026-09-21", headers=ana).json()["meals"]

    client.delete(f"/api/v1/meal_photo/meals/{meal.id}", headers=ana)

    history = client.get("/api/v1/checklist_log/meals?date=2026-09-21", headers=ana).json()
    assert history["meals"] == []


def test_deleting_a_meal_removes_its_quick_tap_answers(client, ana, uploads, db_session):
    """IT-05 / AC-1, NFR-12: 'derived data' covers the answers the meal caused to exist.

    `linked_entity_id` has no foreign key, so these would otherwise be left dangling.
    """
    owner = user_id(client, ana)
    meal = make_meal(db_session, owner, LOGGED_AT, NUTRITION)
    question = client.get(
        "/api/v1/quick_tap/next",
        params={
            "trigger": "meal_logged",
            "linked_entity_type": "meal_log",
            "linked_entity_id": str(meal.id),
        },
        headers=ana,
    ).json()["question"]
    client.post(
        "/api/v1/quick_tap/responses",
        json={
            "question_id": question["id"],
            "option_value": question["options"][0]["value"],
            "linked_entity_type": "meal_log",
            "linked_entity_id": str(meal.id),
        },
        headers=ana,
    )
    assert count(db_session, QuickTapResponse) == 1

    client.delete(f"/api/v1/meal_photo/meals/{meal.id}", headers=ana)

    assert count(db_session, QuickTapResponse) == 0


def test_deleting_a_meal_leaves_other_meals_alone(client, ana, uploads, db_session):
    owner = user_id(client, ana)
    doomed = make_meal(db_session, owner, LOGGED_AT, NUTRITION)
    kept = make_meal(db_session, owner, LOGGED_AT, NUTRITION)

    client.delete(f"/api/v1/meal_photo/meals/{doomed.id}", headers=ana)

    assert [m.id for m in db_session.scalars(select(MealLog))] == [kept.id]


def test_deleting_another_users_meal_is_refused_and_deletes_nothing(
    client, ana, uploads, db_session
):
    """IT-05 / AC-3, SC-01: Ben cannot delete Ana's meal."""
    meal = make_meal(db_session, user_id(client, ana), LOGGED_AT, NUTRITION)
    ben = signup(client, BEN)

    response = client.delete(f"/api/v1/meal_photo/meals/{meal.id}", headers=ben)

    assert response.status_code == 404, response.text
    assert count(db_session, MealLog) == 1


def test_deleting_an_unknown_meal_is_404(client, ana, uploads):
    assert client.delete(f"/api/v1/meal_photo/meals/{uuid.uuid4()}", headers=ana).status_code == 404


def test_deleting_a_meal_twice_is_404_the_second_time(client, ana, uploads, db_session):
    meal = make_meal(db_session, user_id(client, ana), LOGGED_AT, NUTRITION)
    assert client.delete(f"/api/v1/meal_photo/meals/{meal.id}", headers=ana).status_code == 204
    assert client.delete(f"/api/v1/meal_photo/meals/{meal.id}", headers=ana).status_code == 404


# ---- Diet plans (AC-2) ----


def test_deleting_a_plan_removes_the_plan_its_instances_and_its_pdf(
    client, ana, uploads, db_session
):
    """IT-05 / AC-2, NFR-12: the PDF and the checklist it generated are gone."""
    owner = user_id(client, ana)
    file_ref = stored_pdf(uploads, owner)
    plan = make_plan(db_session, owner)
    plan.source_file = file_ref
    db_session.commit()
    client.get("/api/v1/checklist_log/checklist?date=2026-09-22", headers=ana)
    assert count(db_session, ChecklistInstance) == 1
    assert (uploads / file_ref).is_file()

    response = client.delete(f"/api/v1/diet_plan/plans/{plan.id}", headers=ana)

    assert response.status_code == 204, response.text
    assert count(db_session, DietPlan) == 0
    assert count(db_session, ChecklistInstance) == 0
    assert not (uploads / file_ref).exists()


def test_a_deleted_plan_is_no_longer_the_active_plan(client, ana, uploads, db_session):
    """IT-05 / AC-2: with the plan gone there is no active plan and no checklist."""
    plan = make_plan(db_session, user_id(client, ana))
    assert client.get("/api/v1/diet_plan/active", headers=ana).status_code == 200

    client.delete(f"/api/v1/diet_plan/plans/{plan.id}", headers=ana)

    assert client.get("/api/v1/diet_plan/active", headers=ana).status_code == 404
    assert client.get("/api/v1/checklist_log/checklist", headers=ana).status_code == 404


def test_deleting_a_plan_removes_its_quick_tap_answers(client, ana, uploads, db_session):
    owner = user_id(client, ana)
    plan = make_plan(db_session, owner)
    db_session.add(
        QuickTapResponse(
            id=uuid.uuid4(),
            user_id=owner,
            question_id="plan_intent_today",
            response={"value": "strict", "label": "Strictly"},
            linked_entity_type=LinkedEntityType.diet_plan,
            linked_entity_id=plan.id,
        )
    )
    db_session.commit()

    client.delete(f"/api/v1/diet_plan/plans/{plan.id}", headers=ana)

    assert count(db_session, QuickTapResponse) == 0


def test_deleting_another_users_plan_is_refused_and_deletes_nothing(
    client, ana, uploads, db_session
):
    """IT-05 / AC-3, SC-01: plans are private to their owner."""
    plan = make_plan(db_session, user_id(client, ana))
    ben = signup(client, BEN)

    response = client.delete(f"/api/v1/diet_plan/plans/{plan.id}", headers=ben)

    assert response.status_code == 404, response.text
    assert count(db_session, DietPlan) == 1


def test_deleting_an_unknown_plan_is_404(client, ana, uploads):
    assert client.delete(f"/api/v1/diet_plan/plans/{uuid.uuid4()}", headers=ana).status_code == 404


def test_deleting_a_plan_whose_file_is_already_gone_still_succeeds(
    client, ana, uploads, db_session
):
    """A missing file must not block the user from deleting their data (NFR-12)."""
    owner = user_id(client, ana)
    file_ref = stored_pdf(uploads, owner)
    plan = make_plan(db_session, owner)
    plan.source_file = file_ref
    db_session.commit()
    (uploads / file_ref).unlink()

    assert client.delete(f"/api/v1/diet_plan/plans/{plan.id}", headers=ana).status_code == 204
    assert count(db_session, DietPlan) == 0
