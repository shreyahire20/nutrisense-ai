"""Database backend for uploaded files (`UPLOAD_STORAGE=database`).

Serverless hosts (Vercel Functions) give each request a fresh, throw-away disk, so a photo saved
by /analyze may not exist when /confirm runs on another instance. This backend keeps the
already-encrypted bytes in the `stored_uploads` table instead. The storage modules call it with
the same `ref` strings they use for the disk, so nothing above them changes.

Each call uses its own short session and commits at once, matching the disk backend, where a
written file exists independently of the request's database transaction.
"""

import uuid
from functools import lru_cache

from sqlalchemy import create_engine, delete, select
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.models import StoredUpload


@lru_cache
def _session_factory(database_url: str) -> sessionmaker[Session]:
    return sessionmaker(bind=create_engine(database_url, pool_pre_ping=True))


def _session() -> Session:
    return _session_factory(get_settings().database_url)()


def save(ref: str, user_id: uuid.UUID, data: bytes) -> None:
    with _session() as session, session.begin():
        session.add(StoredUpload(ref=ref, user_id=user_id, data=data))


def exists(ref: str, user_id: uuid.UUID) -> bool:
    with _session() as session:
        found = session.scalar(
            select(StoredUpload.ref).where(StoredUpload.ref == ref, StoredUpload.user_id == user_id)
        )
    return found is not None


def read(ref: str, user_id: uuid.UUID) -> bytes | None:
    with _session() as session:
        return session.scalar(
            select(StoredUpload.data).where(
                StoredUpload.ref == ref, StoredUpload.user_id == user_id
            )
        )


def remove(ref: str, user_id: uuid.UUID) -> None:
    with _session() as session, session.begin():
        session.execute(
            delete(StoredUpload).where(StoredUpload.ref == ref, StoredUpload.user_id == user_id)
        )
