"""IT-08 – verifies AC-7, AC-8 of specs/NUTRI-14.md (FR-27, FR-28): meal history filtered by
date and scoped to the caller, and dashboard totals that match the meals in the period."""

import time
from datetime import UTC, datetime

import pytest

from app.models.enums import MealStatus
from tests.checklist_fakes import ANA, BEN, make_meal, signup, user_id

MONDAY = datetime(2026, 9, 21, 8, 0, tzinfo=UTC)
MONDAY_LATER = datetime(2026, 9, 21, 19, 0, tzinfo=UTC)
TUESDAY = datetime(2026, 9, 22, 8, 0, tzinfo=UTC)

BREAKFAST = {"calories": 320.0, "protein_g": 12.5, "carbs_g": 48.0, "fat_g": 7.5}
DINNER = {"calories": 610.0, "protein_g": 41.0, "carbs_g": 55.5, "fat_g": 22.0}


@pytest.fixture
def ana(client):
    return signup(client, ANA)


@pytest.fixture
def ana_id(client, ana):
    return user_id(client, ana)


def history(client, headers, day):
    return client.get(f"/api/v1/checklist_log/meals?date={day}", headers=headers)


def summary(client, headers, period, day):
    return client.get(f"/api/v1/checklist_log/summary?period={period}&date={day}", headers=headers)


def test_history_returns_the_meals_logged_on_that_date(client, ana, ana_id, db_session):
    """IT-08 / AC-7, FR-27: only that date's meals, newest first."""
    make_meal(db_session, ana_id, MONDAY, BREAKFAST)
    make_meal(db_session, ana_id, MONDAY_LATER, DINNER)
    make_meal(db_session, ana_id, TUESDAY, BREAKFAST)

    response = history(client, ana, "2026-09-21")
    assert response.status_code == 200, response.text
    meals = response.json()["meals"]
    assert len(meals) == 2
    assert [m["logged_at"] for m in meals] == sorted((m["logged_at"] for m in meals), reverse=True)
    assert meals[0]["total_nutrition"]["calories"] == 610.0


def test_history_includes_the_meals_items(client, ana, ana_id, db_session):
    make_meal(db_session, ana_id, MONDAY, BREAKFAST)
    meal = history(client, ana, "2026-09-21").json()["meals"][0]
    assert [item["label"] for item in meal["items"]] == ["oats"]
    assert meal["items"][0]["food_db_ref"] == "usda:123"


def test_history_for_an_empty_date_is_an_empty_list(client, ana, ana_id, db_session):
    make_meal(db_session, ana_id, MONDAY, BREAKFAST)
    assert history(client, ana, "2026-09-25").json()["meals"] == []


def test_history_excludes_unconfirmed_meals(client, ana, ana_id, db_session):
    """NFR-04: a meal that was never confirmed is not part of the diary."""
    make_meal(db_session, ana_id, MONDAY, BREAKFAST, status=MealStatus.pending)
    assert history(client, ana, "2026-09-21").json()["meals"] == []


def test_history_is_private_to_its_owner(client, ana, ana_id, db_session):
    """IT-08 / AC-7, SC-01: Ben's history must not contain Ana's meals."""
    make_meal(db_session, ana_id, MONDAY, BREAKFAST)
    ben = signup(client, BEN)
    assert history(client, ben, "2026-09-21").json()["meals"] == []


def test_history_answers_within_two_seconds(client, ana, ana_id, db_session):
    """IT-08 / AC-7, FR-27: a full day of meals returns within 2 s."""
    for hour in range(8, 20):
        make_meal(db_session, ana_id, MONDAY.replace(hour=hour), BREAKFAST)
    started = time.perf_counter()
    response = history(client, ana, "2026-09-21")
    elapsed = time.perf_counter() - started
    assert response.status_code == 200
    assert len(response.json()["meals"]) == 12
    assert elapsed < 2.0, f"history took {elapsed:.2f}s"


def test_history_rejects_an_invalid_date(client, ana):
    assert client.get("/api/v1/checklist_log/meals?date=nope", headers=ana).status_code == 422


def test_daily_summary_totals_match_that_days_meals(client, ana, ana_id, db_session):
    """IT-08 / AC-8, FR-28: totals equal the sum of the period's logged meals."""
    make_meal(db_session, ana_id, MONDAY, BREAKFAST)
    make_meal(db_session, ana_id, MONDAY_LATER, DINNER)
    make_meal(db_session, ana_id, TUESDAY, BREAKFAST)

    body = summary(client, ana, "day", "2026-09-21").json()
    assert body["meal_count"] == 2
    assert body["totals"]["calories"] == 930.0
    assert body["totals"]["protein_g"] == 53.5
    assert [d["date"] for d in body["days"]] == ["2026-09-21"]


def test_weekly_summary_covers_the_iso_week_with_a_daily_breakdown(client, ana, ana_id, db_session):
    """IT-08 / AC-8: Monday–Sunday totals plus one entry per day."""
    make_meal(db_session, ana_id, MONDAY, BREAKFAST)
    make_meal(db_session, ana_id, TUESDAY, DINNER)

    body = summary(client, ana, "week", "2026-09-23").json()
    assert body["start"] == "2026-09-21"
    assert body["end"] == "2026-09-27"
    assert body["meal_count"] == 2
    assert body["totals"]["calories"] == 930.0
    assert len(body["days"]) == 7
    by_date = {d["date"]: d for d in body["days"]}
    assert by_date["2026-09-21"]["totals"]["calories"] == 320.0
    assert by_date["2026-09-24"]["meal_count"] == 0
    assert by_date["2026-09-24"]["totals"]["calories"] == 0


def test_summary_of_an_empty_day_is_zero(client, ana, ana_id, db_session):
    body = summary(client, ana, "day", "2026-09-25").json()
    assert body["meal_count"] == 0
    assert body["totals"]["calories"] == 0


def test_summary_counts_a_meal_without_nutrition_but_adds_nothing(client, ana, ana_id, db_session):
    """FR-10: a meal with no food-database match must not have numbers invented for it."""
    make_meal(db_session, ana_id, MONDAY, BREAKFAST)
    make_meal(db_session, ana_id, MONDAY_LATER, None)
    body = summary(client, ana, "day", "2026-09-21").json()
    assert body["meal_count"] == 2
    assert body["totals"]["calories"] == 320.0


def test_summary_is_private_to_its_owner(client, ana, ana_id, db_session):
    make_meal(db_session, ana_id, MONDAY, BREAKFAST)
    ben = signup(client, BEN)
    assert summary(client, ben, "day", "2026-09-21").json()["meal_count"] == 0


def test_summary_rejects_an_unknown_period(client, ana):
    assert summary(client, ana, "fortnight", "2026-09-21").status_code == 422
