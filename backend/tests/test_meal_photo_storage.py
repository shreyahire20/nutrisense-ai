"""WP3-T01 – verifies AC-1 and AC-7 of specs/NUTRI-11.md (FR-05, SC-01): image type sniffing
and photo paths that never escape the caller's own folder."""

import uuid

from app.meal_photo.storage import delete_photo, resolve_photo, save_photo, sniff_mime

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 16
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 16
WEBP = b"RIFF\x00\x00\x00\x00WEBPVP8 " + b"\x00" * 16


def test_sniff_mime_known_types():
    """WP3-T01 / AC-1: JPEG, PNG and WebP are recognised by magic bytes, not by extension."""
    assert sniff_mime(JPEG) == "image/jpeg"
    assert sniff_mime(PNG) == "image/png"
    assert sniff_mime(WEBP) == "image/webp"


def test_sniff_mime_rejects_other_content():
    """WP3-T01 / AC-1: text, PDFs and empty payloads are not images."""
    assert sniff_mime(b"%PDF-1.4 ...") is None
    assert sniff_mime(b"hello") is None
    assert sniff_mime(b"") is None


def test_save_and_resolve_photo_for_owner(tmp_path):
    """WP3-T01 / AC-1: the photo is stored under meals/<user_id>/ and resolves for its owner."""
    user_id = uuid.uuid4()
    ref = save_photo(tmp_path, user_id, JPEG, "image/jpeg")
    assert ref.startswith(f"meals/{user_id}/")
    assert ref.endswith(".jpg")
    path = resolve_photo(tmp_path, user_id, ref)
    assert path is not None and path.read_bytes() == JPEG
    delete_photo(tmp_path, user_id, ref)
    assert resolve_photo(tmp_path, user_id, ref) is None


def test_resolve_photo_rejects_traversal_and_other_user(tmp_path):
    """WP3-T01 / AC-7, SC-01: another user's ref, traversal and unknown files resolve to None."""
    owner, other = uuid.uuid4(), uuid.uuid4()
    ref = save_photo(tmp_path, owner, PNG, "image/png")
    assert resolve_photo(tmp_path, other, ref) is None
    assert resolve_photo(tmp_path, owner, f"meals/{owner}/../{owner}/x.png") is None
    assert resolve_photo(tmp_path, owner, "../../etc/passwd") is None
    assert resolve_photo(tmp_path, owner, f"meals/{owner}/{uuid.uuid4()}.png") is None
    assert resolve_photo(tmp_path, owner, "") is None
