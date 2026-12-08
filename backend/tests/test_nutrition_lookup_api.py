"""WP4-T06 and AC-9 – verify AC-8 and AC-9 of specs/NUTRI-12.md (FR-10, NFR-06, NFR-10,
NFR-11): the food-database search endpoint and the settings-driven choice of lookup."""

import uuid
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.auth.dependencies import get_current_user
from app.config import get_settings
from app.main import create_app
from app.nutrition_lookup.dependencies import get_nutrition_lookup
from app.nutrition_lookup.service import NoopNutritionLookup, UsdaNutritionLookup
from tests.meal_photo_fakes import FakeLookup

USER = SimpleNamespace(id=uuid.uuid4(), active=True)


@pytest.fixture
def make_client():
    def factory(lookup=None) -> TestClient:
        app = create_app()
        app.dependency_overrides[get_current_user] = lambda: USER
        if lookup is not None:
            app.dependency_overrides[get_nutrition_lookup] = lambda: lookup
        return TestClient(app)

    return factory


def test_search_returns_records(make_client):
    """WP4-T06 / AC-8: candidates with ref, label, serving and per-serving nutrition."""
    response = make_client(FakeLookup()).get(
        "/api/v1/nutrition_lookup/search", params={"q": "Grilled Chicken"}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["query"] == "Grilled Chicken"
    assert body["results"] == [
        {
            "food_db_ref": "fdc:171077",
            "label": "Chicken, broilers or fryers, breast, grilled",
            "serving_g": 100,
            "serving_label": "100 g",
            "nutrition": {"calories": 165, "protein_g": 31, "carbs_g": 0, "fat_g": 3.6},
        }
    ]


def test_search_unknown_label_empty(make_client):
    body = make_client(FakeLookup()).get("/api/v1/nutrition_lookup/search?q=unicorn").json()
    assert body["results"] == []


@pytest.mark.parametrize("q", ["a", "x" * 121])
def test_search_requires_q_length(make_client, q):
    """WP4-T06 / AC-8: q must be 2–120 characters."""
    response = make_client(FakeLookup()).get("/api/v1/nutrition_lookup/search", params={"q": q})
    assert response.status_code == 422


def test_search_usda_down_503(make_client):
    """WP4-T06 / AC-8, NFR-10: outage is a readable 503."""
    response = make_client(FakeLookup(status="unavailable")).get(
        "/api/v1/nutrition_lookup/search?q=rice"
    )
    assert response.status_code == 503
    assert response.json()["detail"] == (
        "The food database is not reachable right now. Please try again."
    )


def test_search_not_configured_503(make_client):
    """WP4-T06 / AC-8: without USDA_API_KEY the endpoint says so instead of returning []."""
    response = make_client().get("/api/v1/nutrition_lookup/search?q=rice")
    assert response.status_code == 503
    assert response.json()["detail"] == "Nutrition lookup is not configured on this server."


def test_get_nutrition_lookup_noop_without_key():
    """AC-9 / NFR-11: no key → NoopNutritionLookup, startup never fails."""
    assert isinstance(get_nutrition_lookup(get_settings()), NoopNutritionLookup)


def test_get_nutrition_lookup_usda_with_key_is_cached(monkeypatch):
    """AC-9 / AC-4: with a key the USDA lookup is built once per settings (one shared cache)."""
    monkeypatch.setenv("USDA_API_KEY", "usda-key")
    monkeypatch.setenv("USDA_TIMEOUT_SECONDS", "0.7")
    monkeypatch.setenv("NUTRITION_CACHE_TTL_SECONDS", "10")
    monkeypatch.setenv("NUTRITION_CACHE_MAX_ENTRIES", "5")
    get_settings.cache_clear()
    settings = get_settings()
    assert settings.usda_timeout_seconds == 0.7
    assert settings.nutrition_cache_ttl_seconds == 10
    assert settings.nutrition_cache_max_entries == 5

    first = get_nutrition_lookup(settings)
    assert isinstance(first, UsdaNutritionLookup)
    assert get_nutrition_lookup(settings) is first


def test_meal_photo_dependency_alias():
    """AC-9: meal_photo keeps re-exporting the dependency so WP3 overrides still apply."""
    from app.meal_photo import dependencies

    assert dependencies.get_nutrition_lookup is get_nutrition_lookup
