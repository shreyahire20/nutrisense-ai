"""Encryption at rest for uploaded files (NFR-07; specs/NUTRI-15.md AC-5, AC-6).

The whole of the project's cryptography lives here, behind `encrypt`/`decrypt`, so the storage
modules stay about files and WP9 can delete this module wholesale if the deployment platform's
object store does encryption itself (NFR-11).

Fernet is AES-128-CBC with an HMAC, so a tampered file fails loudly instead of decrypting to
garbage. The key is configuration (`UPLOAD_ENCRYPTION_KEY`) and never a constant here; with no
key configured both functions are the identity, which is the local-development default.
"""

from cryptography.fernet import Fernet, InvalidToken


class CryptoError(Exception):
    """The bytes could not be decrypted with this key — wrong key, or the file was altered."""


def _cipher(key: str) -> Fernet:
    try:
        return Fernet(key.encode() if isinstance(key, str) else key)
    except (ValueError, TypeError) as error:
        raise CryptoError("upload encryption key is not a valid Fernet key") from error


def encrypt(data: bytes, key: str | None) -> bytes:
    """Ciphertext for `data`, or `data` unchanged when no key is configured."""
    if not key:
        return data
    return _cipher(key).encrypt(data)


def decrypt(data: bytes, key: str | None) -> bytes:
    """Plaintext for `data`, or `data` unchanged when no key is configured.

    Raises CryptoError when the key is wrong or the stored bytes have been tampered with.
    """
    if not key:
        return data
    try:
        return _cipher(key).decrypt(data)
    except InvalidToken as error:
        raise CryptoError("stored file could not be decrypted") from error
