"""WP1-T02 – verifies AC-2 (Foundation): all runtime config comes from environment variables."""

import pytest
from pydantic import ValidationError

from app.config import Settings

REQUIRED = {
    "DATABASE_URL": "postgresql+psycopg://u:p@db:5432/nutri",
    "JWT_SECRET": "test-secret-test-secret-test-secret-0123",
}


def test_settings_reads_env(monkeypatch):
    """WP1-T02 / AC-2: every configured variable is read from the environment."""
    for key, value in REQUIRED.items():
        monkeypatch.setenv(key, value)
    monkeypatch.setenv("GEMINI_API_KEY", "gem-key")
    monkeypatch.setenv("USDA_API_KEY", "usda-key")
    monkeypatch.setenv("UPLOAD_DIR", "/data/uploads")

    settings = Settings(_env_file=None)

    assert settings.database_url == REQUIRED["DATABASE_URL"]
    assert settings.jwt_secret == REQUIRED["JWT_SECRET"]
    assert settings.gemini_api_key == "gem-key"
    assert settings.usda_api_key == "usda-key"
    assert settings.upload_dir == "/data/uploads"


def test_external_api_keys_are_optional(monkeypatch):
    """WP1-T02 / AC-2: Gemini and USDA keys are not required at startup (used from WP3/WP4)."""
    for key, value in REQUIRED.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.delenv("USDA_API_KEY", raising=False)
    monkeypatch.delenv("UPLOAD_DIR", raising=False)

    settings = Settings(_env_file=None)

    assert settings.gemini_api_key is None
    assert settings.usda_api_key is None
    assert settings.upload_dir == "./uploads"


@pytest.mark.parametrize("missing", ["DATABASE_URL", "JWT_SECRET"])
def test_settings_missing_required_fails(monkeypatch, missing):
    """WP1-T02 / AC-2: the API refuses to start without DATABASE_URL or JWT_SECRET."""
    for key, value in REQUIRED.items():
        monkeypatch.setenv(key, value)
    monkeypatch.delenv(missing, raising=False)

    with pytest.raises(ValidationError) as exc_info:
        Settings(_env_file=None)

    assert missing.lower() in str(exc_info.value)


def test_app_startup_fails_without_required_config(monkeypatch):
    """WP1-T02 / AC-2: the API refuses to start (startup raises) when JWT_SECRET is missing."""
    from fastapi.testclient import TestClient

    from app.config import get_settings
    from app.main import create_app

    monkeypatch.setenv("DATABASE_URL", REQUIRED["DATABASE_URL"])
    monkeypatch.delenv("JWT_SECRET", raising=False)
    get_settings.cache_clear()

    with pytest.raises(ValidationError, match="jwt_secret"), TestClient(create_app()):
        pass


def test_plain_postgres_urls_use_the_psycopg_driver(monkeypatch):
    """Neon/Vercel hand out postgres:// URLs; the API must still use psycopg 3."""
    from app.config import get_settings

    for url in ("postgres://u:p@host/db?sslmode=require", "postgresql://u:p@host/db"):
        monkeypatch.setenv("DATABASE_URL", url)
        get_settings.cache_clear()
        assert get_settings().database_url.startswith("postgresql+psycopg://u:p@host/db")
    monkeypatch.setenv("DATABASE_URL", "postgresql+psycopg://u:p@host/db")
    get_settings.cache_clear()
    assert get_settings().database_url == "postgresql+psycopg://u:p@host/db"
