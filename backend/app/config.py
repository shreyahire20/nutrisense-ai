"""Runtime configuration (AC-2). Every value comes from the environment or a local .env file."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Required at startup
    database_url: str
    # HS256 key; PyJWT requires >= 32 bytes (openssl rand -hex 32)
    jwt_secret: str = Field(min_length=32)
    # Access-token lifetime (FR-03); 24 h by default, no refresh tokens in Phase 1
    jwt_expires_minutes: int = 1440

    # Origins allowed to call the API from a browser (the Vite dev server by default)
    cors_origins: list[str] = ["http://localhost:5173"]

    # Google Gemini – food identification (FR-06) and diet-plan extraction (FR-19).
    # Without a key the photo endpoints answer 503 "not configured" instead of failing startup.
    gemini_api_key: str | None = None
    # Chosen on 2026-09-21 measurements (specs/NUTRI-11.md finding 9): the lite alias answered
    # every time in 3–13 s while the full Flash models were throttled or thinking past 20 s.
    gemini_model: str = "gemini-flash-lite-latest"
    # Gemini 3.x full models "think" before answering; set to "minimal" for those to stay near
    # the 5 s NFR-01 target. Empty sends no thinking config (lite models reject/ignore it).
    gemini_thinking_level: str = ""
    # Upper bound on one identification round-trip (NFR-01 targets 5 s; this is the hard stop)
    gemini_timeout_seconds: float = 60
    # USDA FoodData Central – nutrition values (FR-10). Without a key items are logged
    # without nutrition and the search endpoint answers 503 "not configured".
    usda_api_key: str | None = None
    # Per-lookup bound; above the 1 s NFR-02 budget on purpose so a cold cache still gets values
    # from a normal 300–600 ms round-trip (specs/NUTRI-12.md, time budget)
    usda_timeout_seconds: float = 2.0
    # In-process label → record cache (TR-03): 24 h, 2000 labels
    nutrition_cache_ttl_seconds: int = 86400
    nutrition_cache_max_entries: int = 2000

    # Local upload location; replaced by encrypted object storage in WP9 (NFR-07)
    upload_dir: str = "./uploads"
    # Where uploads live: "disk" (UPLOAD_DIR, the default and the Docker deployment) or
    # "database" (the stored_uploads table), for serverless hosts such as Vercel whose disk
    # does not survive between requests (docs/DEPLOYMENT-VERCEL.md).
    upload_storage: Literal["disk", "database"] = "disk"
    # Fernet key encrypting stored photos and PDFs at rest (NFR-07; generate with
    # `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`).
    # Unset means uploads are stored in the clear — acceptable locally, never in deployment.
    upload_encryption_key: str | None = None
    # Largest accepted meal photo (FR-05)
    max_upload_bytes: int = 10 * 1024 * 1024

    @field_validator("database_url")
    @classmethod
    def _use_psycopg_driver(cls, value: str) -> str:
        """Hosted Postgres (Neon via the Vercel integration) hands out plain `postgres://` or
        `postgresql://` URLs, which SQLAlchemy maps to psycopg2. This project ships psycopg 3."""
        for prefix in ("postgres://", "postgresql://"):
            if value.startswith(prefix):
                return "postgresql+psycopg://" + value[len(prefix) :]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
