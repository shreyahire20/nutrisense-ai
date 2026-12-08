"""UPLOAD_STORAGE=database: photos and PDFs kept in `stored_uploads` for serverless hosting
(docs/DEPLOYMENT-VERCEL.md). The same ownership (SC-01) and encryption (NFR-07) rules as the
disk backend apply, and the disk is never touched."""

import uuid

import pytest
from cryptography.fernet import Fernet
from sqlalchemy import delete, select, text

from app.common import upload_db
from app.config import get_settings
from app.diet_plan.storage import delete_pdf, read_pdf, resolve_pdf, save_pdf
from app.meal_photo.storage import delete_photo, read_photo, resolve_photo, save_photo
from app.models import StoredUpload

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 16
PDF = b"%PDF-1.4 fake plan"


@pytest.fixture
def database_storage(monkeypatch, db_url, migrated_engine):
    """Database backend against the test database, with two committed users."""
    monkeypatch.setenv("DATABASE_URL", db_url)
    monkeypatch.setenv("UPLOAD_STORAGE", "database")
    monkeypatch.setenv("UPLOAD_ENCRYPTION_KEY", Fernet.generate_key().decode())
    get_settings.cache_clear()
    owner, other = uuid.uuid4(), uuid.uuid4()
    with migrated_engine.begin() as conn:
        for user_id in (owner, other):
            conn.execute(
                text("INSERT INTO users (id, email, password_hash) VALUES (:id, :email, 'x')"),
                {"id": user_id, "email": f"{user_id}@example.com"},
            )
    yield owner, other
    with migrated_engine.begin() as conn:
        conn.execute(delete(StoredUpload))
        conn.execute(text("DELETE FROM users WHERE id IN (:a, :b)"), {"a": owner, "b": other})
    upload_db._session_factory(db_url).kw["bind"].dispose()
    upload_db._session_factory.cache_clear()


def test_photo_round_trip_in_database(database_storage, tmp_path, migrated_engine):
    owner, _ = database_storage
    ref = save_photo(tmp_path, owner, JPEG, "image/jpeg")
    assert ref.startswith(f"meals/{owner}/") and ref.endswith(".jpg")
    assert list(tmp_path.iterdir()) == []  # nothing written to disk
    assert resolve_photo(tmp_path, owner, ref) is not None
    assert read_photo(tmp_path, owner, ref) == JPEG
    with migrated_engine.connect() as conn:
        stored = conn.scalar(select(StoredUpload.data).where(StoredUpload.ref == ref))
    assert stored != JPEG  # encrypted at rest (NFR-07)
    delete_photo(tmp_path, owner, ref)
    assert resolve_photo(tmp_path, owner, ref) is None
    assert read_photo(tmp_path, owner, ref) is None


def test_pdf_round_trip_in_database(database_storage, tmp_path):
    owner, _ = database_storage
    ref = save_pdf(tmp_path, owner, PDF)
    assert ref.startswith(f"plans/{owner}/") and ref.endswith(".pdf")
    assert resolve_pdf(tmp_path, owner, ref) is not None
    assert read_pdf(tmp_path, owner, ref) == PDF
    delete_pdf(tmp_path, owner, ref)
    assert resolve_pdf(tmp_path, owner, ref) is None


def test_database_refs_never_resolve_for_another_user(database_storage, tmp_path):
    owner, other = database_storage
    photo = save_photo(tmp_path, owner, JPEG, "image/jpeg")
    plan = save_pdf(tmp_path, owner, PDF)
    assert resolve_photo(tmp_path, other, photo) is None
    assert read_photo(tmp_path, other, photo) is None
    assert resolve_pdf(tmp_path, other, plan) is None
    assert resolve_photo(tmp_path, owner, f"meals/{owner}/../{owner}/x.jpg") is None
    assert resolve_photo(tmp_path, owner, "") is None
    # Another user's delete is a no-op.
    delete_photo(tmp_path, other, photo)
    assert resolve_photo(tmp_path, owner, photo) is not None
