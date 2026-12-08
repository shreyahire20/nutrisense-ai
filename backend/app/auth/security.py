"""Password hashing and JWT issue/verify (FR-01, FR-03, FR-04). No DB access here – UT-03."""

import uuid
from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.config import Settings

ALGORITHM = "HS256"


class InvalidTokenError(Exception):
    """Token is malformed, badly signed, expired, or carries no usable subject."""


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt(rounds=12)).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:  # not a bcrypt hash
        return False


def create_access_token(user_id: uuid.UUID, settings: Settings) -> str:
    now = datetime.now(UTC)
    claims = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=settings.jwt_expires_minutes),
    }
    return jwt.encode(claims, settings.jwt_secret, algorithm=ALGORITHM)


def decode_access_token(token: str, settings: Settings) -> uuid.UUID:
    try:
        claims = jwt.decode(
            token,
            settings.jwt_secret,
            algorithms=[ALGORITHM],
            options={"require": ["sub", "exp"]},
        )
    except jwt.PyJWTError as exc:
        raise InvalidTokenError(str(exc)) from exc
    try:
        return uuid.UUID(str(claims["sub"]))
    except ValueError as exc:
        raise InvalidTokenError("sub is not a UUID") from exc
