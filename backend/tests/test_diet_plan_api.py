"""WP5-T03 and IT-04 – verify AC-1, AC-2, AC-3, AC-4, AC-10 of specs/NUTRI-13.md (FR-18, FR-19,
FR-20, NFR-03, NFR-05, NFR-10) without a database: the current user and the Gemini client are
injected, so the extract endpoint is exercised end to end with a fake."""

import uuid
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.auth.dependencies import get_current_user
from app.config import get_settings
from app.diet_plan.service import SCANNED_CONFIDENCE_FACTOR, SCANNED_WARNING
from app.main import create_app
from app.meal_photo.dependencies import get_gemini_client
from tests.diet_plan_fakes import TWO_PAGE_PLAN, FakeGemini, blank_pdf, failing_gemini

USER = SimpleNamespace(id=uuid.uuid4(), active=True)


@pytest.fixture
def upload_dir(tmp_path, monkeypatch):
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    get_settings.cache_clear()
    return tmp_path


@pytest.fixture
def make_client(upload_dir):
    def factory(gemini=None) -> TestClient:
        app = create_app()
        app.dependency_overrides[get_current_user] = lambda: USER
        if gemini is not None:
            app.dependency_overrides[get_gemini_client] = lambda: gemini
        return TestClient(app)

    return factory


def upload(client: TestClient, data: bytes, filename="plan.pdf", content_type="application/pdf"):
    return client.post("/api/v1/diet_plan/extract", files={"file": (filename, data, content_type)})


def test_extract_response_shape_and_bands(make_client, upload_dir):
    """WP5-T03 / AC-1, AC-2: file stored, structured rules with ids, confidences and bands."""
    gemini = FakeGemini()
    response = upload(make_client(gemini), TWO_PAGE_PLAN)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["file_ref"].startswith(f"plans/{USER.id}/")
    assert (upload_dir / body["file_ref"]).read_bytes() == TWO_PAGE_PLAN
    assert body["source"] == "text"
    assert isinstance(body["extraction_ms"], int) and body["extraction_ms"] >= 0
    assert body["warnings"] == []

    slots = body["meal_slots"]
    assert [s["name"] for s in slots] == ["Breakfast", "Lunch"]
    assert slots[0]["time_hint"] == "7:30"
    assert slots[0]["confidence"] == 0.95 and slots[0]["confidence_band"] == "high"
    assert slots[1]["confidence_band"] == "medium"
    assert [i["text"] for i in slots[0]["items"]] == ["oats 60 g with skimmed milk", "1 banana"]
    assert slots[0]["items"][0]["confidence_band"] == "high"

    targets = body["targets"]
    assert targets[0] == {
        "id": targets[0]["id"],
        "name": "calories",
        "value": 1800,
        "unit": "kcal",
        "confidence": 0.9,
        "confidence_band": "high",
    }
    restrictions = body["restrictions"]
    assert restrictions[0]["kind"] == "allergy" and restrictions[0]["confidence_band"] == "high"
    assert restrictions[1]["kind"] == "limit" and restrictions[1]["confidence_band"] == "low"

    ids = [s["id"] for s in slots] + [i["id"] for s in slots for i in s["items"]]
    ids += [t["id"] for t in targets] + [r["id"] for r in restrictions]
    assert len(set(ids)) == len(ids)


def test_text_pdf_sends_text_not_bytes(make_client):
    """IT-04 (text half) / AC-3: the text layer goes to Gemini, the PDF bytes stay here."""
    gemini = FakeGemini()
    assert upload(make_client(gemini), TWO_PAGE_PLAN).status_code == 200
    ((payload, mime_type),) = gemini.calls
    assert mime_type == "text/plain"
    text = payload.decode()
    assert "protein 110 g" in text and "NUT ALLERGY" in text
    assert "\f" in text  # pages joined with form feeds
    assert not payload.startswith(b"%PDF-")


def test_scanned_pdf_uses_multimodal_and_flags_lower_confidence(make_client):
    """IT-04 / AC-4, FR-20: no text layer -> PDF bytes to Gemini, source scanned, reduced
    confidences and a warning."""
    gemini = FakeGemini()
    scan = blank_pdf(2)
    response = upload(make_client(gemini), scan)
    assert response.status_code == 200, response.text
    assert gemini.calls == [(scan, "application/pdf")]
    body = response.json()
    assert body["source"] == "scanned"
    assert body["warnings"] == [SCANNED_WARNING]
    slot = body["meal_slots"][0]
    assert slot["confidence"] == pytest.approx(0.95 * SCANNED_CONFIDENCE_FACTOR)
    assert slot["confidence_band"] == "medium"
    assert slot["items"][0]["confidence"] == pytest.approx(0.95 * SCANNED_CONFIDENCE_FACTOR)
    assert body["targets"][1]["confidence"] == pytest.approx(0.65 * SCANNED_CONFIDENCE_FACTOR)
    assert body["targets"][1]["confidence_band"] == "low"


def test_extract_rejects_non_pdf_415(make_client, upload_dir):
    """WP5-T03 / AC-1: a JPEG renamed .pdf is refused and nothing is stored."""
    gemini = FakeGemini()
    response = upload(make_client(gemini), b"\xff\xd8\xff\xe0" + b"\x00" * 32)
    assert response.status_code == 415
    assert "PDF" in response.json()["detail"]
    assert gemini.calls == []
    assert not (upload_dir / "plans").exists()


def test_extract_rejects_oversize_413(make_client, monkeypatch):
    monkeypatch.setenv("MAX_UPLOAD_BYTES", "1024")
    get_settings.cache_clear()
    response = upload(make_client(FakeGemini()), b"%PDF-1.4\n" + b"0" * 2048)
    assert response.status_code == 413
    assert "too large" in response.json()["detail"].lower()


def test_extract_requires_file_422(make_client):
    assert make_client(FakeGemini()).post("/api/v1/diet_plan/extract").status_code == 422


def test_extract_unreadable_pdf_503_and_file_removed(make_client, upload_dir):
    """AC-10: bytes pypdf cannot open -> 503, file removed, Gemini never called."""
    gemini = FakeGemini()
    response = upload(make_client(gemini), b"%PDF-1.4\nnot really a pdf")
    assert response.status_code == 503
    assert "couldn't read this diet plan" in response.json()["detail"]
    assert gemini.calls == []
    assert list((upload_dir / "plans").rglob("*.pdf")) == []


def test_extract_gemini_failure_503_and_file_removed(make_client, upload_dir):
    """WP5-T03 / AC-10, NFR-10: timeout or SDK error -> 503 with a human message, no file."""
    response = upload(make_client(failing_gemini()), TWO_PAGE_PLAN)
    assert response.status_code == 503
    assert response.json()["detail"] == (
        "We couldn't read this diet plan right now. Please try again or upload a different PDF."
    )
    assert list((upload_dir / "plans").rglob("*.pdf")) == []


def test_extract_without_api_key_503(make_client, monkeypatch):
    """WP5-T03 / AC-10: no GEMINI_API_KEY -> 503 'not configured', never a crash."""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    get_settings.cache_clear()
    response = upload(make_client(), TWO_PAGE_PLAN)
    assert response.status_code == 503
    assert "not configured" in response.json()["detail"]
