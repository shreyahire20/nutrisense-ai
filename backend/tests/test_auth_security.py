"""UT-03, WP2-T01, WP2-T02 – verify AC-1, AC-3, AC-4, AC-5 of specs/NUTRI-10.md without a DB:
password hashing, JWT issue/verify, preference catalogue validation."""

import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from pydantic import ValidationError

from app.auth.preferences import GOALS, RESTRICTIONS
from app.auth.schemas import PreferencesRequest
from app.auth.security import (
    InvalidTokenError,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.config import get_settings


def test_password_hash_is_bcrypt_and_verifies():
    """WP2-T01 / AC-1, FR-01: hash is bcrypt (never plaintext) and verifies the password."""
    hashed = hash_password("correct horse battery")
    assert hashed.startswith("$2b$")
    assert "correct horse" not in hashed
    assert verify_password("correct horse battery", hashed)


def test_wrong_password_does_not_verify():
    """WP2-T01 / AC-1, FR-01: a different password does not verify."""
    assert not verify_password("nope", hash_password("correct horse battery"))


def test_valid_token_yields_user_id():
    """UT-03 / AC-3, FR-03: a freshly issued token decodes to the user id it was issued for,
    and carries sub/iat/exp with exp = iat + JWT_EXPIRES_MINUTES."""
    settings = get_settings()
    user_id = uuid.uuid4()
    token = create_access_token(user_id, settings)

    assert decode_access_token(token, settings) == user_id

    claims = jwt.decode(token, settings.jwt_secret, algorithms=["HS256"])
    assert claims["sub"] == str(user_id)
    assert claims["exp"] - claims["iat"] == settings.jwt_expires_minutes * 60


def test_expired_token_rejected():
    """UT-03 / AC-4, FR-04: an expired token is rejected."""
    settings = get_settings()
    past = datetime.now(UTC) - timedelta(minutes=5)
    token = jwt.encode(
        {"sub": str(uuid.uuid4()), "iat": past - timedelta(hours=1), "exp": past},
        settings.jwt_secret,
        algorithm="HS256",
    )
    with pytest.raises(InvalidTokenError):
        decode_access_token(token, settings)


@pytest.mark.parametrize("token", ["", "not.a.jwt", "abc", "eyJhbGciOiJIUzI1NiJ9.e30."])
def test_malformed_token_rejected(token):
    """UT-03 / AC-4, FR-04: malformed tokens are rejected."""
    with pytest.raises(InvalidTokenError):
        decode_access_token(token, get_settings())


def test_wrong_secret_rejected():
    """UT-03 / AC-4, FR-03: a token signed with another secret is rejected."""
    settings = get_settings()
    token = jwt.encode(
        {"sub": str(uuid.uuid4()), "exp": datetime.now(UTC) + timedelta(hours=1)},
        "another-secret-another-secret-another-secret",
        algorithm="HS256",
    )
    with pytest.raises(InvalidTokenError):
        decode_access_token(token, settings)


def test_token_without_valid_sub_rejected():
    """UT-03 / AC-4: a well-signed token whose sub is not a UUID is rejected."""
    settings = get_settings()
    token = jwt.encode(
        {"sub": "not-a-uuid", "exp": datetime.now(UTC) + timedelta(hours=1)},
        settings.jwt_secret,
        algorithm="HS256",
    )
    with pytest.raises(InvalidTokenError):
        decode_access_token(token, settings)


def test_preferences_catalogue_accepts_known_values():
    """WP2-T02 / AC-5, FR-02: every catalogue value is accepted; empty lists are valid."""
    PreferencesRequest(restrictions=[o.value for o in RESTRICTIONS], goals=[o.value for o in GOALS])
    PreferencesRequest(restrictions=[], goals=[])


def test_preferences_catalogue_rejects_unknown_values():
    """WP2-T02 / AC-5, NFR-09: values outside the fixed tap-only catalogues are rejected."""
    with pytest.raises(ValidationError):
        PreferencesRequest(restrictions=["free text"], goals=[])
    with pytest.raises(ValidationError):
        PreferencesRequest(restrictions=[], goals=["free text"])
