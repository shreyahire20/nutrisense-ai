"""IT-02 – verifies AC-5, AC-6, AC-7 of specs/NUTRI-11.md (FR-05–FR-11, NFR-04): meal pipeline
+ nutrition lookup + persistence. Only corrected, confirmed items are stored; nutrients trace
to the lookup's record; nothing is written before confirmation."""

import json
from datetime import UTC, datetime
from pathlib import Path

import pytest
from sqlalchemy import func, select

from app.config import get_settings
from app.meal_photo.dependencies import get_gemini_client, get_nutrition_lookup
from app.models import FoodItem, MealLog
from app.models.enums import MealSource, MealStatus
from tests.meal_photo_fakes import JPEG, FakeGemini, FakeLookup

# RG-01 (CONTEXT.md §9): part of the Must-have smoke suite — `pytest -m regression`.
pytestmark = pytest.mark.regression

ANA = {"email": "ana@example.com", "password": "correct horse", "name": "Ana"}
BEN = {"email": "ben@example.com", "password": "correct horse", "name": "Ben"}


@pytest.fixture
def api(client, tmp_path, monkeypatch):
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    get_settings.cache_clear()
    client.app.dependency_overrides[get_gemini_client] = lambda: FakeGemini()
    client.app.dependency_overrides[get_nutrition_lookup] = lambda: FakeLookup()
    return client


def signup(api, payload) -> dict[str, str]:
    token = api.post("/api/v1/auth/signup", json=payload).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def analyze(api, headers) -> dict:
    response = api.post(
        "/api/v1/meal_photo/analyze",
        files={"file": ("plate.jpg", JPEG, "image/jpeg")},
        headers=headers,
    )
    assert response.status_code == 200, response.text
    return response.json()


def count(db_session, model) -> int:
    return db_session.scalar(select(func.count()).select_from(model))


def test_analyze_persists_nothing(api, db_session):
    """IT-02 / AC-5, NFR-04: analysis writes no meal_logs or food_items rows."""
    headers = signup(api, ANA)
    analyze(api, headers)
    assert count(db_session, MealLog) == 0
    assert count(db_session, FoodItem) == 0


def test_confirm_stores_only_submitted_items_with_portion(api, db_session):
    """IT-02 / AC-6, FR-08, FR-09, FR-11: corrected + selected items become the meal."""
    headers = signup(api, ANA)
    analysis = analyze(api, headers)
    # User corrected "tofu" → "paneer", enlarged the rice, and dropped nothing else; tofu's
    # original low-confidence row is deliberately not resubmitted as-is.
    payload = {
        "image_ref": analysis["image_ref"],
        "items": [
            {"label": "grilled chicken", "confidence": 0.92, "portion_size": "medium"},
            {"label": "paneer", "confidence": 0.35, "portion_size": "small"},
        ],
    }
    before = datetime.now(UTC)
    response = api.post("/api/v1/meal_photo/confirm", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    body = response.json()

    meal = db_session.scalar(select(MealLog))
    assert count(db_session, MealLog) == 1
    assert body["id"] == str(meal.id)
    assert meal.status == MealStatus.confirmed
    assert meal.source == MealSource.photo
    assert meal.image_ref == analysis["image_ref"]
    assert meal.confirmed_at >= before and meal.logged_at >= before
    me = api.get("/api/v1/auth/me", headers=headers).json()
    assert str(meal.user_id) == str(meal.created_by) == me["id"]

    items = db_session.scalars(select(FoodItem).order_by(FoodItem.label)).all()
    assert [(i.label, i.confidence, i.portion) for i in items] == [
        (
            "grilled chicken",
            0.92,
            {"size": "medium", "multiplier": 1.0, "serving_g": 100, "grams": 100},
        ),
        ("paneer", 0.35, {"size": "small", "multiplier": 0.75, "serving_g": None, "grams": None}),
    ]
    assert [i["label"] for i in body["items"]] == ["grilled chicken", "paneer"]
    assert "white rice" not in [i.label for i in items]


def test_confirm_uses_nutrition_lookup_and_totals(api, db_session):
    """IT-02 / AC-6, FR-07, FR-10: nutrition traces to the lookup record, scaled by portion."""
    headers = signup(api, ANA)
    analysis = analyze(api, headers)
    payload = {
        "image_ref": analysis["image_ref"],
        "items": [
            {"label": "grilled chicken", "confidence": 0.92, "portion_size": "large"},
            {"label": "white rice", "confidence": 0.6, "portion_size": "medium"},
        ],
        "logged_at": "2026-09-20T12:30:00Z",
    }
    body = api.post("/api/v1/meal_photo/confirm", json=payload, headers=headers).json()
    chicken = db_session.scalar(select(FoodItem).where(FoodItem.label == "grilled chicken"))
    rice = db_session.scalar(select(FoodItem).where(FoodItem.label == "white rice"))
    assert chicken.food_db_ref == "fdc:171077"
    assert chicken.nutrition == {"calories": 247.5, "protein_g": 46.5, "carbs_g": 0, "fat_g": 5.4}
    assert rice.food_db_ref is None and rice.nutrition is None
    assert body["total_nutrition"] == {
        "calories": 247.5,
        "protein_g": 46.5,
        "carbs_g": 0,
        "fat_g": 5.4,
    }
    assert body["logged_at"].startswith("2026-09-20T12:30:00")
    assert body["items"][1]["nutrition"] is None
    assert [i["nutrition_status"] for i in body["items"]] == ["found", "not_found"]
    assert body["message"] is None
    assert isinstance(body["lookup_ms"], int) and body["lookup_ms"] >= 0


def test_confirm_empty_items_422(api, db_session):
    """IT-02 / AC-6: confirming with no items is rejected; nothing is stored."""
    headers = signup(api, ANA)
    analysis = analyze(api, headers)
    response = api.post(
        "/api/v1/meal_photo/confirm",
        json={"image_ref": analysis["image_ref"], "items": []},
        headers=headers,
    )
    assert response.status_code == 422
    assert count(db_session, MealLog) == 0


@pytest.mark.parametrize("bad_size", ["huge", "", "MEDIUM"])
def test_confirm_invalid_portion_422(api, bad_size):
    """IT-02 / AC-4, AC-6: only small/medium/large are accepted portion sizes."""
    headers = signup(api, ANA)
    analysis = analyze(api, headers)
    response = api.post(
        "/api/v1/meal_photo/confirm",
        json={
            "image_ref": analysis["image_ref"],
            "items": [{"label": "rice", "confidence": 0.9, "portion_size": bad_size}],
        },
        headers=headers,
    )
    assert response.status_code == 422


def test_confirm_foreign_image_ref_404(api, db_session):
    """IT-02 / AC-7, SC-01: another user's photo cannot be confirmed as one's own meal."""
    ana, ben = signup(api, ANA), signup(api, BEN)
    analysis = analyze(api, ana)
    response = api.post(
        "/api/v1/meal_photo/confirm",
        json={
            "image_ref": analysis["image_ref"],
            "items": [{"label": "rice", "confidence": 0.9, "portion_size": "medium"}],
        },
        headers=ben,
    )
    assert response.status_code == 404
    assert count(db_session, MealLog) == 0


@pytest.mark.parametrize("ref", ["meals/../../etc/passwd", "meals/nobody/x.jpg", "missing.jpg"])
def test_confirm_missing_photo_404(api, db_session, ref):
    """IT-02 / AC-7: unknown or traversal refs are 404 and write nothing."""
    headers = signup(api, ANA)
    response = api.post(
        "/api/v1/meal_photo/confirm",
        json={
            "image_ref": ref,
            "items": [{"label": "rice", "confidence": 0.9, "portion_size": "medium"}],
        },
        headers=headers,
    )
    assert response.status_code == 404
    assert count(db_session, MealLog) == 0


def confirm_two_items(api, headers, analysis):
    payload = {
        "image_ref": analysis["image_ref"],
        "items": [
            {"label": "grilled chicken", "confidence": 0.92, "portion_size": "medium"},
            {"label": "white rice", "confidence": 0.6, "portion_size": "medium"},
        ],
    }
    return api.post("/api/v1/meal_photo/confirm", json=payload, headers=headers)


def test_confirm_survives_usda_outage(api, db_session):
    """WP4-T04 / AC-5 (NFR-02, NFR-10, TR-03): the food database being down never blocks
    logging – the meal is saved, items are marked unavailable and the user is told."""
    api.app.dependency_overrides[get_nutrition_lookup] = lambda: FakeLookup(status="unavailable")
    headers = signup(api, ANA)
    response = confirm_two_items(api, headers, analyze(api, headers))

    assert response.status_code == 201, response.text
    body = response.json()
    assert count(db_session, MealLog) == 1 and count(db_session, FoodItem) == 2
    assert [i["nutrition_status"] for i in body["items"]] == ["unavailable", "unavailable"]
    assert all(i["nutrition"] is None and i["food_db_ref"] is None for i in body["items"])
    assert body["total_nutrition"] is None
    assert body["message"] == (
        "We couldn't look up nutrition for 2 items. The meal is saved without those values."
    )


def test_confirm_lookups_run_concurrently(api, db_session):
    """WP4-T05 / AC-7 (NFR-02): n items with a 0.3 s lookup each finish in one round-trip."""
    api.app.dependency_overrides[get_nutrition_lookup] = lambda: FakeLookup(delay=0.3)
    headers = signup(api, ANA)
    analysis = analyze(api, headers)
    payload = {
        "image_ref": analysis["image_ref"],
        "items": [
            {"label": label, "confidence": 0.9, "portion_size": "medium"}
            for label in ["grilled chicken", "white rice", "salad", "bread"]
        ],
    }
    body = api.post("/api/v1/meal_photo/confirm", json=payload, headers=headers).json()
    assert 300 <= body["lookup_ms"] < 600, body["lookup_ms"]


def test_confirm_traces_nutrition_to_usda_record(api, db_session):
    """IT-02 ext. / AC-6 (FR-10, FR-11): through the real USDA lookup (HTTP faked with recorded
    fixture JSON) each stored item points at an fdc record and carries its scaled values."""
    import httpx

    from app.integrations.usda import FoodDataCentralClient
    from app.nutrition_lookup.service import TtlCache, UsdaNutritionLookup

    fixtures = Path(__file__).parent / "fixtures"

    def handler(request: httpx.Request) -> httpx.Response:
        if json.loads(request.content)["query"] == "grilled chicken":
            return httpx.Response(200, text=(fixtures / "usda_search_chicken.json").read_text())
        return httpx.Response(200, json={"totalHits": 0, "foods": []})

    usda = FoodDataCentralClient("k", 1.0, transport=httpx.MockTransport(handler))
    lookup = UsdaNutritionLookup(usda, TtlCache(60, 10), 1.0)
    api.app.dependency_overrides[get_nutrition_lookup] = lambda: lookup
    headers = signup(api, ANA)
    analysis = analyze(api, headers)
    payload = {
        "image_ref": analysis["image_ref"],
        "items": [
            {"label": "grilled chicken", "confidence": 0.92, "portion_size": "large"},
            {"label": "white rice", "confidence": 0.6, "portion_size": "medium"},
        ],
    }
    response = api.post("/api/v1/meal_photo/confirm", json=payload, headers=headers)
    assert response.status_code == 201, response.text
    body = response.json()

    chicken = db_session.scalar(select(FoodItem).where(FoodItem.label == "grilled chicken"))
    rice = db_session.scalar(select(FoodItem).where(FoodItem.label == "white rice"))
    assert chicken.food_db_ref == "fdc:2646170"
    # 118 g serving (1 small breast) × 1.5 = 177 g; per-serving 186.4 kcal × 1.5
    assert chicken.portion == {"size": "large", "multiplier": 1.5, "serving_g": 118.0, "grams": 177}
    assert chicken.nutrition == {"calories": 279.6, "protein_g": 56.2, "carbs_g": 0, "fat_g": 5.8}
    assert rice.food_db_ref is None and rice.nutrition is None
    assert body["total_nutrition"] == chicken.nutrition
    assert [i["nutrition_status"] for i in body["items"]] == ["found", "not_found"]
    assert body["message"] is None
