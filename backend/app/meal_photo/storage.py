"""Photo storage for the meal pipeline (FR-05). Local `UPLOAD_DIR` volume in Phase 1 dev;
WP9 (NUTRI-17) swaps this module for encrypted object storage (NFR-07). `image_ref` values
are relative paths `meals/<user_id>/<uuid>.<ext>` so a ref can only resolve for its owner.

Bytes are encrypted on the way in and decrypted on the way out (NFR-07, SC-02), so nothing
above this module sees anything but the plaintext photo.
"""

import uuid
from pathlib import Path, PurePosixPath

from app.common import upload_db
from app.common.crypto import decrypt, encrypt
from app.config import get_settings

ALLOWED_TYPES: dict[str, str] = {
    "image/jpeg": "jpg",
    "image/png": "png",
    "image/webp": "webp",
}


def sniff_mime(data: bytes) -> str | None:
    """Detect JPEG / PNG / WebP from magic bytes; None for anything else."""
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    return None


def _in_database() -> bool:
    return get_settings().upload_storage == "database"


def _owned_ref(user_id: uuid.UUID, image_ref: str) -> bool:
    """True when `image_ref` names a file directly in the owner's folder (SC-01), checked on the
    string alone so the database backend applies the same rule as the disk backend."""
    path = PurePosixPath(image_ref)
    return ".." not in path.parts and path.parent == PurePosixPath("meals", str(user_id))


def _user_dir(upload_dir: Path, user_id: uuid.UUID) -> Path:
    return Path(upload_dir) / "meals" / str(user_id)


def save_photo(upload_dir: Path, user_id: uuid.UUID, data: bytes, mime_type: str) -> str:
    name = f"{uuid.uuid4()}.{ALLOWED_TYPES[mime_type]}"
    ref = f"meals/{user_id}/{name}"
    ciphertext = encrypt(data, get_settings().upload_encryption_key)
    if _in_database():
        upload_db.save(ref, user_id, ciphertext)
        return ref
    folder = _user_dir(upload_dir, user_id)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / name).write_bytes(ciphertext)
    return ref


def resolve_photo(upload_dir: Path, user_id: uuid.UUID, image_ref: str) -> Path | None:
    """Path of an existing photo owned by `user_id`, or None (SC-01: no cross-user access)."""
    if not image_ref:
        return None
    if _in_database():
        if _owned_ref(user_id, image_ref) and upload_db.exists(image_ref, user_id):
            return Path(image_ref)
        return None
    folder = _user_dir(upload_dir, user_id).resolve()
    candidate = (Path(upload_dir) / image_ref).resolve()
    if candidate.parent != folder or not candidate.is_file():
        return None
    return candidate


def read_photo(upload_dir: Path, user_id: uuid.UUID, image_ref: str) -> bytes | None:
    """The decrypted photo owned by `user_id`, or None when it does not resolve (SC-01)."""
    if _in_database():
        stored = upload_db.read(image_ref, user_id) if _owned_ref(user_id, image_ref) else None
        if stored is None:
            return None
        return decrypt(stored, get_settings().upload_encryption_key)
    path = resolve_photo(upload_dir, user_id, image_ref)
    if path is None:
        return None
    return decrypt(path.read_bytes(), get_settings().upload_encryption_key)


def delete_photo(upload_dir: Path, user_id: uuid.UUID, image_ref: str) -> None:
    if _in_database():
        if image_ref and _owned_ref(user_id, image_ref):
            upload_db.remove(image_ref, user_id)
        return
    path = resolve_photo(upload_dir, user_id, image_ref)
    if path is not None:
        path.unlink(missing_ok=True)
