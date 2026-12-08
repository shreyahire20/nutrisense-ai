"""WP3-T02 and UT-04 (endpoint half) – verify AC-1, AC-2, AC-3, AC-8 of specs/NUTRI-11.md
(FR-05, FR-06, FR-12, NFR-01, NFR-05, NFR-10) without a database: the current user and the
Gemini client are injected, so the analyze endpoint is exercised end to end with a fake."""

import uuid
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.auth.dependencies import get_current_user
from app.config import get_settings
from app.main import create_app
from app.meal_photo.dependencies import get_gemini_client
from tests.meal_photo_fakes import JPEG, FakeGemini, failing_gemini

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


def upload(client: TestClient, data: bytes, filename="plate.jpg", content_type="image/jpeg"):
    return client.post("/api/v1/meal_photo/analyze", files={"file": (filename, data, content_type)})


def test_analyze_returns_items_with_confidence_portion_and_selected(make_client, upload_dir):
    """UT-04, AC-2, AC-3 / FR-06, FR-12, NFR-05: one item per food; selected iff conf >= 0.6."""
    gemini = FakeGemini()
    response = upload(make_client(gemini), JPEG)
    assert response.status_code == 200, response.text
    body = response.json()
    assert gemini.calls == [(JPEG, "image/jpeg")]
    assert body["image_ref"].startswith(f"meals/{USER.id}/")
    assert (upload_dir / body["image_ref"]).read_bytes() == JPEG
    assert isinstance(body["analysis_ms"], int) and body["analysis_ms"] >= 0
    assert [i["label"] for i in body["items"]] == ["grilled chicken", "white rice", "tofu"]
    assert [i["selected"] for i in body["items"]] == [True, True, False]
    assert body["items"][0]["confidence"] == 0.92
    assert body["items"][0]["portion_size"] == "medium"
    assert body["items"][0]["alternatives"] == ["roast turkey"]
    assert body["items"][2]["alternatives"] == ["paneer", "feta"]
    assert len({i["id"] for i in body["items"]}) == 3


def test_analyze_sniffs_type_not_extension(make_client):
    """AC-1 / FR-05: a PNG named .jpg is still accepted, as image/png."""
    gemini = FakeGemini()
    png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    assert upload(make_client(gemini), png, "photo.jpg").status_code == 200
    assert gemini.calls[0][1] == "image/png"


def test_analyze_rejects_non_image_415(make_client, upload_dir):
    """WP3-T02 / AC-1: a non-image upload gets a readable 415 and nothing is stored."""
    response = upload(
        make_client(FakeGemini()), b"%PDF-1.4 not a photo", "plan.pdf", "application/pdf"
    )
    assert response.status_code == 415
    assert "JPEG" in response.json()["detail"]
    assert not list(upload_dir.rglob("*.*"))


def test_analyze_rejects_oversize_413(make_client, monkeypatch, upload_dir):
    """WP3-T02 / AC-1: files over the configured limit get 413."""
    monkeypatch.setenv("MAX_UPLOAD_BYTES", "100")
    get_settings.cache_clear()
    response = upload(make_client(FakeGemini()), JPEG + b"\x00" * 200)
    assert response.status_code == 413
    assert "10" not in response.json()["detail"] or "MB" in response.json()["detail"]
    assert not list(upload_dir.rglob("*.*"))


def test_analyze_missing_file_422(make_client):
    """WP3-T02 / AC-1: no file field → 422."""
    assert make_client(FakeGemini()).post("/api/v1/meal_photo/analyze").status_code == 422


def test_analyze_gemini_failure_503_and_photo_removed(make_client, upload_dir):
    """WP3-T02 / AC-8, NFR-10: Gemini failure → human-readable 503; stored photo is removed."""
    response = upload(make_client(failing_gemini()), JPEG)
    assert response.status_code == 503
    assert response.json()["detail"] == (
        "We couldn't analyse this photo right now. Please try again."
    )
    assert not list(upload_dir.rglob("*.*"))


def test_analyze_without_api_key_503(make_client):
    """WP3-T02 / AC-8: no GEMINI_API_KEY → 503 'not configured', not a crash."""
    response = upload(make_client(), JPEG)
    assert response.status_code == 503
    assert "not configured" in response.json()["detail"]


def test_gemini_client_built_from_settings(monkeypatch):
    """AC-9: with a key configured the dependency builds the real client from settings."""
    monkeypatch.setenv("GEMINI_API_KEY", "k" * 10)
    monkeypatch.setenv("GEMINI_MODEL", "gemini-test")
    get_settings.cache_clear()
    from app.integrations.gemini import GoogleGeminiClient

    client = get_gemini_client(get_settings())
    assert isinstance(client, GoogleGeminiClient)
    assert client._model == "gemini-test"
