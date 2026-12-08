"""IT-03 – verifies AC-5, AC-6, AC-7, AC-9 of specs/NUTRI-13.md (FR-18–FR-23, NFR-04, NFR-14):
PDF parser + checklist service. Confirmed (edited) rules, not the raw extraction, create the
template; no plan exists before confirmation; plans are private to their owner."""

from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select

from app.config import get_settings
from app.meal_photo.dependencies import get_gemini_client
from app.models import ChecklistInstance, DietPlan
from tests.diet_plan_fakes import TWO_PAGE_PLAN, FakeGemini

# RG-01 (CONTEXT.md §9): part of the Must-have smoke suite — `pytest -m regression`.
pytestmark = pytest.mark.regression

ANA = {"email": "ana@example.com", "password": "correct horse", "name": "Ana"}
BEN = {"email": "ben@example.com", "password": "correct horse", "name": "Ben"}


@pytest.fixture
def api(client, tmp_path, monkeypatch):
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    get_settings.cache_clear()
    client.app.dependency_overrides[get_gemini_client] = lambda: FakeGemini()
    return client


def signup(api, payload) -> dict[str, str]:
    token = api.post("/api/v1/auth/signup", json=payload).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def extract(api, headers) -> dict:
    response = api.post(
        "/api/v1/diet_plan/extract",
        files={"file": ("plan.pdf", TWO_PAGE_PLAN, "application/pdf")},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    return response.json()


def count(db_session, model) -> int:
    return db_session.scalar(select(func.count()).select_from(model))


# The user renamed a slot, dropped the banana, added a snack, corrected protein and added a
# restriction the extraction missed. None of the raw values below match PLAN in the fakes.
EDITED = {
    "meal_slots": [
        {"name": "Morning meal", "time_hint": "7:30", "items": ["oats 60 g with skimmed milk"]},
        {"name": "Lunch", "time_hint": "13:00", "items": ["grilled chicken 150 g", "salad"]},
        {"name": "Afternoon snack", "items": ["20 g almonds"]},
    ],
    "targets": [
        {"name": "calories", "value": 1800, "unit": "kcal"},
        {"name": "protein", "value": 120, "unit": "g"},
    ],
    "restrictions": [
        {"text": "no peanuts", "kind": "allergy"},
        {"text": "no fried food", "kind": "avoid"},
    ],
}


def test_extract_persists_nothing(api, db_session):
    """IT-03 / AC-5, NFR-04: extraction writes no diet_plans or checklist_instances rows."""
    headers = signup(api, ANA)
    extract(api, headers)
    assert count(db_session, DietPlan) == 0
    assert count(db_session, ChecklistInstance) == 0


def test_confirm_stores_edited_rules_not_raw_extraction(api, db_session):
    """IT-03 / AC-6, FR-21, FR-22, NFR-14: the plan row holds exactly what the user confirmed."""
    headers = signup(api, ANA)
    extraction = extract(api, headers)
    before = datetime.now(UTC)
    response = api.post(
        "/api/v1/diet_plan/confirm",
        json={"file_ref": extraction["file_ref"], **EDITED},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    body = response.json()

    assert count(db_session, DietPlan) == 1
    plan = db_session.scalar(select(DietPlan))
    assert body["id"] == str(plan.id)
    assert plan.confirmed is True and body["confirmed"] is True
    assert plan.confirmed_at >= before
    assert plan.source_file == extraction["file_ref"]
    assert plan.user_id == plan.created_by
    assert plan.restrictions == EDITED["restrictions"]
    assert plan.daily_targets == {"targets": EDITED["targets"]}
    assert body["restrictions"] == EDITED["restrictions"]
    assert body["daily_targets"] == plan.daily_targets


def test_confirm_builds_checklist_template(api, db_session):
    """IT-03 / AC-6, FR-23: the template is built from the submitted slots, in order."""
    headers = signup(api, ANA)
    extraction = extract(api, headers)
    body = api.post(
        "/api/v1/diet_plan/confirm",
        json={"file_ref": extraction["file_ref"], **EDITED},
        headers=headers,
    ).json()
    slots = body["checklist_template"]["slots"]
    assert [s["name"] for s in slots] == ["Morning meal", "Lunch", "Afternoon snack"]
    assert slots[0]["items"] == ["oats 60 g with skimmed milk"]
    assert slots[2]["time_hint"] is None
    assert all(s["id"] for s in slots)
    plan = db_session.scalar(select(DietPlan))
    assert plan.checklist_template == body["checklist_template"]
    # Instances are generated on demand by day (WP6), not at confirmation.
    assert count(db_session, ChecklistInstance) == 0


def test_confirm_empty_slots_422(api, db_session):
    headers = signup(api, ANA)
    extraction = extract(api, headers)
    response = api.post(
        "/api/v1/diet_plan/confirm",
        json={
            "file_ref": extraction["file_ref"],
            "meal_slots": [],
            "targets": [],
            "restrictions": [],
        },
        headers=headers,
    )
    assert response.status_code == 422
    assert "at least one meal slot" in response.text.lower()
    assert count(db_session, DietPlan) == 0


def test_confirm_foreign_file_ref_404(api, db_session):
    """IT-03 / AC-7, SC-01: another user's PDF, a traversal or a missing file -> 404."""
    ana, ben = signup(api, ANA), signup(api, BEN)
    extraction = extract(api, ana)
    for ref in (extraction["file_ref"], "plans/../../etc/passwd", "plans/x/missing.pdf"):
        response = api.post(
            "/api/v1/diet_plan/confirm", json={"file_ref": ref, **EDITED}, headers=ben
        )
        assert response.status_code == 404, ref
    assert count(db_session, DietPlan) == 0


def test_active_404_when_none(api):
    headers = signup(api, ANA)
    response = api.get("/api/v1/diet_plan/active", headers=headers)
    assert response.status_code == 404
    assert response.json()["detail"] == "No active diet plan yet."


def test_active_returns_latest_confirmed_only_for_owner(api):
    """IT-03 / AC-9: the most recently confirmed plan of the caller; never another user's."""
    ana, ben = signup(api, ANA), signup(api, BEN)
    first = api.post(
        "/api/v1/diet_plan/confirm",
        json={"file_ref": extract(api, ana)["file_ref"], **EDITED},
        headers=ana,
    ).json()
    second_payload = {**EDITED, "meal_slots": [{"name": "Only meal", "items": ["soup"]}]}
    second = api.post(
        "/api/v1/diet_plan/confirm",
        json={"file_ref": extract(api, ana)["file_ref"], **second_payload},
        headers=ana,
    ).json()
    assert first["id"] != second["id"]

    active = api.get("/api/v1/diet_plan/active", headers=ana)
    assert active.status_code == 200
    assert active.json()["id"] == second["id"]
    assert active.json()["checklist_template"]["slots"][0]["name"] == "Only meal"
    assert api.get("/api/v1/diet_plan/active", headers=ben).status_code == 404
