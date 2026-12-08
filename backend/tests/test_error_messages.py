"""US-02 – verifies AC-10 of specs/NUTRI-16.md (NFR-10): every user-facing error path answers
with a clear, human-readable message, and the wording in the review document is the wording the
code actually produces.

A usability review is normally a reading, done once, that rots the moment someone edits a
string. Pinning the exact text here makes the review repeatable: change a message and this test
tells you to update `evaluation/usability/error-messages.md` with it.

NFR-10's own example — "We couldn't read 2 items on this diet plan – tap to enter manually" —
sets the register: say what went wrong, in plain words, and what the user can do next.
"""

import io
import uuid

import pytest

from app.config import get_settings
from app.integrations.gemini import GeminiError
from app.meal_photo.dependencies import get_gemini_client, get_nutrition_lookup
from tests.checklist_fakes import ANA, signup
from tests.diet_plan_fakes import FakeGemini as FakePlanGemini
from tests.meal_photo_fakes import JPEG, FakeGemini, FakeLookup

pytestmark = pytest.mark.regression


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
    return signup(api, ANA)


def detail(response) -> str:
    return response.json()["detail"]


def assert_human(message: str) -> None:
    """The shape NFR-10 asks for: a sentence, not a code or a stack trace."""
    assert message
    assert message[0].isupper(), message
    assert message.endswith((".", "!")) or len(message.split()) >= 3, message
    for forbidden in ("Traceback", "Exception", "None", "null", "500", "sqlalchemy"):
        assert forbidden not in message, message


# ---- Auth (FR-01, FR-04) ----


def test_wrong_password_says_so_without_leaking_which_part_was_wrong(api):
    signup(api, ANA)
    response = api.post(
        "/api/v1/auth/login", json={"email": ANA["email"], "password": "wrong password"}
    )
    assert response.status_code == 401
    assert detail(response) == "Invalid email or password"
    assert_human(detail(response))


def test_signing_up_twice_explains_the_account_exists(api):
    signup(api, ANA)
    response = api.post("/api/v1/auth/signup", json=ANA)
    assert response.status_code == 409
    assert detail(response) == "An account with this email already exists"


def test_an_invalid_token_is_explained(api):
    response = api.get("/api/v1/auth/me", headers={"Authorization": "Bearer not.a.token"})
    assert response.status_code == 401
    assert detail(response) == "Invalid or expired token"


# ---- Meal photo (FR-05, FR-06) ----


def test_a_non_image_upload_names_the_formats_that_work(api, headers):
    response = api.post(
        "/api/v1/meal_photo/analyze",
        files={"file": ("notes.txt", b"just some text", "text/plain")},
        headers=headers,
    )
    assert response.status_code == 415
    assert detail(response) == (
        "We can only read JPEG, PNG or WebP photos. Please choose another image."
    )
    assert_human(detail(response))


def test_an_oversized_photo_states_the_limit(api, headers, monkeypatch):
    monkeypatch.setenv("MAX_UPLOAD_BYTES", str(1024 * 1024))
    get_settings.cache_clear()
    big = b"\xff\xd8\xff" + b"\x00" * (2 * 1024 * 1024)
    response = api.post(
        "/api/v1/meal_photo/analyze",
        files={"file": ("big.jpg", io.BytesIO(big), "image/jpeg")},
        headers=headers,
    )
    assert response.status_code == 413
    assert detail(response) == "That photo is too large. Please use one under 1 MB."


def test_a_failing_vision_model_offers_a_retry(api, headers):
    api.app.dependency_overrides[get_gemini_client] = lambda: FakeGemini(
        error=GeminiError("upstream exploded")
    )
    response = api.post(
        "/api/v1/meal_photo/analyze",
        files={"file": ("meal.jpg", JPEG, "image/jpeg")},
        headers=headers,
    )
    assert response.status_code == 503
    assert detail(response) == "We couldn't analyse this photo right now. Please try again."
    assert_human(detail(response))
    # NFR-10: the user is told what to do next, and nothing about the upstream failure.
    assert "exploded" not in detail(response)


def test_confirming_an_unknown_photo_says_so(api, headers):
    response = api.post(
        "/api/v1/meal_photo/confirm",
        json={
            "image_ref": "meals/nobody/none.jpg",
            "items": [{"label": "oats", "confidence": 0.9, "portion_size": "medium"}],
        },
        headers=headers,
    )
    assert response.status_code == 404
    assert detail(response) == "Photo not found."


def test_deleting_an_unknown_meal_says_so(api, headers):
    response = api.delete(f"/api/v1/meal_photo/meals/{uuid.uuid4()}", headers=headers)
    assert response.status_code == 404
    assert detail(response) == "Meal not found."


# ---- Diet plan (FR-18, FR-20) ----


def test_a_non_pdf_plan_names_the_format_that_works(api, headers):
    response = api.post(
        "/api/v1/diet_plan/extract",
        files={"file": ("plan.docx", b"PK\x03\x04 not a pdf", "application/octet-stream")},
        headers=headers,
    )
    assert response.status_code == 415
    assert detail(response) == "We can only read PDF diet plans. Please choose a PDF file."
    assert_human(detail(response))


def test_a_failing_extraction_offers_a_retry_or_another_file(api, headers):
    api.app.dependency_overrides[get_gemini_client] = lambda: FakePlanGemini(
        error=GeminiError("upstream exploded")
    )
    from tests.diet_plan_fakes import TWO_PAGE_PLAN

    response = api.post(
        "/api/v1/diet_plan/extract",
        files={"file": ("plan.pdf", TWO_PAGE_PLAN, "application/pdf")},
        headers=headers,
    )
    assert response.status_code == 503
    assert detail(response) == (
        "We couldn't read this diet plan right now. Please try again or upload a different PDF."
    )


def test_no_active_plan_explains_how_to_get_one(api, headers):
    """NFR-10: the checklist's empty state tells the user what to do, not just that it is empty."""
    response = api.get("/api/v1/checklist_log/checklist", headers=headers)
    assert response.status_code == 404
    assert detail(response) == (
        "No active diet plan yet. Upload a diet plan to get your daily checklist."
    )
    assert_human(detail(response))


def test_a_scanned_plan_carries_a_warning_to_check_it(api, headers):
    """FR-20, NFR-05: lower confidence is said out loud, not only encoded in a number."""
    from app.diet_plan.service import SCANNED_WARNING

    assert SCANNED_WARNING == ("Read from a scanned document – please check every rule carefully.")
    assert_human(SCANNED_WARNING)


def test_deleting_an_unknown_plan_says_so(api, headers):
    response = api.delete(f"/api/v1/diet_plan/plans/{uuid.uuid4()}", headers=headers)
    assert response.status_code == 404
    assert detail(response) == "Diet plan not found."


# ---- Quick tap (FR-25) ----


def test_an_unknown_quick_tap_entity_is_explained(api, headers):
    response = api.get(
        "/api/v1/quick_tap/next",
        params={
            "trigger": "meal_logged",
            "linked_entity_type": "meal_log",
            "linked_entity_id": str(uuid.uuid4()),
        },
        headers=headers,
    )
    assert response.status_code == 404
    assert detail(response) == "We couldn't find what this question refers to."
    assert_human(detail(response))


# ---- The review document matches the code (AC-10) ----


REVIEWED = [
    "Invalid email or password",
    "An account with this email already exists",
    "Invalid or expired token",
    "We can only read JPEG, PNG or WebP photos. Please choose another image.",
    "We couldn't analyse this photo right now. Please try again.",
    "Photo not found.",
    "Meal not found.",
    "We can only read PDF diet plans. Please choose a PDF file.",
    "We couldn't read this diet plan right now. Please try again or upload a different PDF.",
    "No active diet plan yet. Upload a diet plan to get your daily checklist.",
    "Read from a scanned document – please check every rule carefully.",
    "Diet plan not found.",
    "We couldn't find what this question refers to.",
    "That checklist item is no longer part of your plan.",
    "AI features are not configured on this server.",
]


def test_every_reviewed_message_appears_in_the_error_review_document():
    """AC-10: the review cannot drift from the code without this test failing."""
    from pathlib import Path

    review = (
        Path(__file__).resolve().parents[2] / "evaluation" / "usability" / "error-messages.md"
    ).read_text()
    missing = [m for m in REVIEWED if m not in review]
    assert missing == [], f"not in the US-02 review document: {missing}"


def test_every_reviewed_message_reads_as_a_human_sentence():
    for message in REVIEWED:
        assert_human(message)
