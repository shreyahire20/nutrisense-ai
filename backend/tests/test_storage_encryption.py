"""SC-02 – verifies AC-5, AC-6 of specs/NUTRI-15.md (NFR-07): uploads are encrypted at rest.

The property under test is the one a storage-configuration review looks for: the bytes sitting
on disk are not the bytes the user uploaded, and only the storage module can turn them back.
"""

import re
import uuid
from pathlib import Path

import pytest
from cryptography.fernet import Fernet

from app.common import crypto
from app.config import get_settings
from app.diet_plan import storage as pdf_storage
from app.meal_photo import storage as photo_storage

JPEG = b"\xff\xd8\xff" + b"SECRET-MEAL-PHOTO-BYTES" * 20
PDF = b"%PDF-1.4 SECRET-DIET-PLAN-CONTENT" * 20

pytestmark = pytest.mark.regression


@pytest.fixture
def key() -> str:
    return Fernet.generate_key().decode()


@pytest.fixture
def encrypted(tmp_path, monkeypatch, key) -> Path:
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    monkeypatch.setenv("UPLOAD_ENCRYPTION_KEY", key)
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


@pytest.fixture
def plaintext(tmp_path, monkeypatch) -> Path:
    """Development default: no key configured, so nothing is encrypted."""
    monkeypatch.setenv("UPLOAD_DIR", str(tmp_path))
    monkeypatch.delenv("UPLOAD_ENCRYPTION_KEY", raising=False)
    get_settings.cache_clear()
    yield tmp_path
    get_settings.cache_clear()


# ---- The crypto module itself ----


def test_encrypt_then_decrypt_returns_the_original(key):
    """SC-02 / AC-5: the round trip is lossless."""
    token = crypto.encrypt(JPEG, key)
    assert crypto.decrypt(token, key) == JPEG


def test_ciphertext_does_not_contain_the_plaintext(key):
    """SC-02 / AC-5: the whole point — the stored bytes do not leak the upload."""
    token = crypto.encrypt(JPEG, key)
    assert JPEG not in token
    assert b"SECRET-MEAL-PHOTO-BYTES" not in token


def test_encrypting_twice_gives_different_ciphertext(key):
    """Fernet includes a random IV, so identical uploads are not identical files."""
    assert crypto.encrypt(JPEG, key) != crypto.encrypt(JPEG, key)


def test_a_wrong_key_cannot_decrypt(key):
    """SC-02 / AC-6: the key is what protects the data, not the file location."""
    token = crypto.encrypt(JPEG, key)
    with pytest.raises(crypto.CryptoError):
        crypto.decrypt(token, Fernet.generate_key().decode())


def test_tampered_ciphertext_is_rejected(key):
    """Fernet is authenticated: a modified file fails rather than decrypting to garbage."""
    token = bytearray(crypto.encrypt(JPEG, key))
    token[-1] ^= 0xFF
    with pytest.raises(crypto.CryptoError):
        crypto.decrypt(bytes(token), key)


def test_no_key_is_a_passthrough(key):
    """Development convenience: without a configured key, storage stays plain."""
    assert crypto.encrypt(JPEG, None) == JPEG
    assert crypto.decrypt(JPEG, None) == JPEG


def test_the_key_is_not_hardcoded_in_the_source():
    """SC-02 / AC-6: the key comes from configuration, never from key material in the source.

    A Fernet key is 44 url-safe base64 characters ending in '='; no string literal in the
    module may look like one, and the module may not mint a key of its own.
    """
    source = Path(crypto.__file__).read_text()
    assert "Fernet.generate_key()" not in source
    assert not re.search(r"['\"][A-Za-z0-9_-]{43}=['\"]", source)


def test_the_key_comes_from_settings():
    """SC-02 / AC-6: storage reads the key from configuration at call time."""
    assert "upload_encryption_key" in Path(photo_storage.__file__).read_text()
    assert "upload_encryption_key" in Path(pdf_storage.__file__).read_text()


# ---- Photo storage (NFR-07) ----


def test_a_stored_photo_is_encrypted_on_disk(encrypted):
    """SC-02 / AC-5, AC-6: inspect the file as a storage review would."""
    owner = uuid.uuid4()
    ref = photo_storage.save_photo(encrypted, owner, JPEG, "image/jpeg")

    on_disk = (encrypted / ref).read_bytes()
    assert on_disk != JPEG
    assert b"SECRET-MEAL-PHOTO-BYTES" not in on_disk


def test_a_stored_photo_reads_back_unchanged(encrypted):
    """SC-02 / AC-5: encryption is invisible to everything above the storage module."""
    owner = uuid.uuid4()
    ref = photo_storage.save_photo(encrypted, owner, JPEG, "image/jpeg")
    assert photo_storage.read_photo(encrypted, owner, ref) == JPEG


def test_a_photo_stored_without_a_key_is_plain(plaintext):
    owner = uuid.uuid4()
    ref = photo_storage.save_photo(plaintext, owner, JPEG, "image/jpeg")
    assert (plaintext / ref).read_bytes() == JPEG
    assert photo_storage.read_photo(plaintext, owner, ref) == JPEG


# ---- PDF storage (NFR-07) ----


def test_a_stored_pdf_is_encrypted_on_disk(encrypted):
    owner = uuid.uuid4()
    ref = pdf_storage.save_pdf(encrypted, owner, PDF)

    on_disk = (encrypted / ref).read_bytes()
    assert on_disk != PDF
    assert b"SECRET-DIET-PLAN-CONTENT" not in on_disk
    assert not on_disk.startswith(b"%PDF-")


def test_a_stored_pdf_reads_back_unchanged(encrypted):
    owner = uuid.uuid4()
    ref = pdf_storage.save_pdf(encrypted, owner, PDF)
    assert pdf_storage.read_pdf(encrypted, owner, ref) == PDF


def test_reading_another_users_upload_returns_nothing(encrypted):
    """SC-01 still holds with encryption in place."""
    owner = uuid.uuid4()
    ref = pdf_storage.save_pdf(encrypted, owner, PDF)
    assert pdf_storage.read_pdf(encrypted, uuid.uuid4(), ref) is None
