"""PDF storage for the diet-plan pipeline (FR-18). Local `UPLOAD_DIR` volume in Phase 1 dev;
WP9 (NUTRI-17) swaps this module for encrypted object storage (NFR-07). `file_ref` values are
relative paths `plans/<user_id>/<uuid>.pdf` so a ref can only resolve for its owner (SC-01).

Bytes are encrypted on the way in and decrypted on the way out (NFR-07, SC-02), so nothing
above this module sees anything but the plaintext PDF.
"""

import uuid
from pathlib import Path

from app.common.crypto import decrypt, encrypt
from app.config import get_settings

PDF_MIME = "application/pdf"


def is_pdf(data: bytes) -> bool:
    return data[:5] == b"%PDF-"


def _user_dir(upload_dir: Path, user_id: uuid.UUID) -> Path:
    return Path(upload_dir) / "plans" / str(user_id)


def save_pdf(upload_dir: Path, user_id: uuid.UUID, data: bytes) -> str:
    folder = _user_dir(upload_dir, user_id)
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4()}.pdf"
    (folder / name).write_bytes(encrypt(data, get_settings().upload_encryption_key))
    return f"plans/{user_id}/{name}"


def resolve_pdf(upload_dir: Path, user_id: uuid.UUID, file_ref: str) -> Path | None:
    """Path of an existing PDF owned by `user_id`, or None (SC-01: no cross-user access)."""
    if not file_ref:
        return None
    folder = _user_dir(upload_dir, user_id).resolve()
    candidate = (Path(upload_dir) / file_ref).resolve()
    if candidate.parent != folder or not candidate.is_file():
        return None
    return candidate


def read_pdf(upload_dir: Path, user_id: uuid.UUID, file_ref: str) -> bytes | None:
    """The decrypted PDF owned by `user_id`, or None when it does not resolve (SC-01)."""
    path = resolve_pdf(upload_dir, user_id, file_ref)
    if path is None:
        return None
    return decrypt(path.read_bytes(), get_settings().upload_encryption_key)


def delete_pdf(upload_dir: Path, user_id: uuid.UUID, file_ref: str) -> None:
    path = resolve_pdf(upload_dir, user_id, file_ref)
    if path is not None:
        path.unlink(missing_ok=True)
