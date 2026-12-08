"""PF-01, PF-02, PF-03 – verify AC-7 of specs/NUTRI-15.md (NFR-01, NFR-02, NFR-03).

What these measure, and what they deliberately do not: Gemini and USDA are stubbed, so the
numbers here are the API's own cost — request parsing, storage, encryption, the database
round trips and serialisation. That is the part the project controls and the part a regression
would show up in. End-to-end latency including the real model round trip is NFR-01/NFR-03's
subject and is measured against the live API in WP8 (NUTRI-16) with the labelled test set.

NFR-02 is the exception: confirmed logging is entirely ours apart from one nutrition lookup,
so PF-02 asserts the requirement's own 1 s budget directly.
"""

import time
from datetime import UTC, datetime
from statistics import median

import pytest

from app.config import get_settings
from app.meal_photo.dependencies import get_gemini_client, get_nutrition_lookup
from tests.diet_plan_fakes import TWO_PAGE_PLAN
from tests.diet_plan_fakes import FakeGemini as FakePlanGemini
from tests.meal_photo_fakes import JPEG, FakeGemini, FakeLookup

pytestmark = pytest.mark.performance

# Budgets for the API's own work (AC-7). Generous enough not to flake on a loaded laptop,
# tight enough that a regression — an N+1 query, a synchronous re-read, an unbounded scan —
# fails the test.
ANALYZE_BUDGET_S = 1.0
CONFIRM_BUDGET_S = 1.0  # NFR-02 itself
EXTRACT_BUDGET_S = 2.0
HISTORY_BUDGET_S = 2.0  # FR-27's own "within 2 s"

REPEATS = 5


@pytest.fixture
def api(client, tmp_path, monkeypatch):
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    get_settings.cache_clear()
    client.app.dependency_overrides[get_gemini_client] = lambda: FakeGemini()
    client.app.dependency_overrides[get_nutrition_lookup] = lambda: FakeLookup()
    yield client
    get_settings.cache_clear()


@pytest.fixture
def headers(api):
    token = api.post(
        "/api/v1/auth/signup",
        json={"email": "perf@example.com", "password": "correct horse", "name": "Perf"},
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def timed(call) -> float:
    started = time.perf_counter()
    response = call()
    elapsed = time.perf_counter() - started
    assert response.status_code < 400, response.text
    return elapsed


def report(name: str, samples: list[float], budget: float) -> None:
    """Fail with the numbers in the message, so a failing run is its own test record."""
    worst, mid = max(samples), median(samples)
    assert mid <= budget, (
        f"{name}: median {mid:.3f}s over the {budget:.1f}s budget "
        f"(worst {worst:.3f}s, samples {[round(s, 3) for s in samples]})"
    )


def test_pf01_photo_analysis_api_overhead(api, headers):
    """PF-01 / AC-7 (NFR-01): the API's own cost of accepting and shaping an analysis.

    CONTEXT.md §9 asks for 20 representative requests; the model call is stubbed here, so the
    sample size is about stability of our own path, not about the model's variance.
    """
    samples = [
        timed(
            lambda: api.post(
                "/api/v1/meal_photo/analyze",
                files={"file": ("meal.jpg", JPEG, "image/jpeg")},
                headers=headers,
            )
        )
        for _ in range(REPEATS)
    ]
    report("PF-01 analyze", samples, ANALYZE_BUDGET_S)


def test_pf02_confirmed_logging_within_one_second(api, headers):
    """PF-02 / AC-7 (NFR-02): confirmation including nutrition lookup and persistence ≤ 1 s.

    This is the one budget that is wholly the project's, so the requirement is asserted as
    written rather than as an overhead figure.
    """
    samples = []
    for _ in range(REPEATS):
        analysis = api.post(
            "/api/v1/meal_photo/analyze",
            files={"file": ("meal.jpg", JPEG, "image/jpeg")},
            headers=headers,
        ).json()
        payload = {
            "image_ref": analysis["image_ref"],
            "items": [
                {"label": item["label"], "confidence": item["confidence"], "portion_size": "medium"}
                for item in analysis["items"]
            ],
            "logged_at": datetime.now(UTC).isoformat(),
        }
        samples.append(
            timed(lambda p=payload: api.post("/api/v1/meal_photo/confirm", json=p, headers=headers))
        )
    report("PF-02 confirm", samples, CONFIRM_BUDGET_S)


def test_pf03_two_page_plan_extraction_api_overhead(api, headers):
    """PF-03 / AC-7 (NFR-03): the API's own cost of extracting a two-page text plan."""
    api.app.dependency_overrides[get_gemini_client] = lambda: FakePlanGemini()
    samples = [
        timed(
            lambda: api.post(
                "/api/v1/diet_plan/extract",
                files={"file": ("plan.pdf", TWO_PAGE_PLAN, "application/pdf")},
                headers=headers,
            )
        )
        for _ in range(REPEATS)
    ]
    report("PF-03 extract", samples, EXTRACT_BUDGET_S)


def test_history_search_within_two_seconds(api, headers):
    """FR-27's own budget, measured over a day's worth of meals rather than one row."""
    for _ in range(12):
        analysis = api.post(
            "/api/v1/meal_photo/analyze",
            files={"file": ("meal.jpg", JPEG, "image/jpeg")},
            headers=headers,
        ).json()
        api.post(
            "/api/v1/meal_photo/confirm",
            json={
                "image_ref": analysis["image_ref"],
                "items": [
                    {"label": "grilled chicken", "confidence": 0.9, "portion_size": "medium"}
                ],
                "logged_at": datetime(2026, 9, 21, 12, 0, tzinfo=UTC).isoformat(),
            },
            headers=headers,
        )
    samples = [
        timed(lambda: api.get("/api/v1/checklist_log/meals?date=2026-09-21", headers=headers))
        for _ in range(REPEATS)
    ]
    report("history search", samples, HISTORY_BUDGET_S)
