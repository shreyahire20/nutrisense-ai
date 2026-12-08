"""IT-01 – verifies AC-1, AC-2, AC-3, AC-5 of specs/NUTRI-10.md (FR-01–FR-04, NFR-06):
auth API + DB: create, login, protected call with/without token, preference survey."""

import uuid

import jwt
import pytest
from sqlalchemy import select

from app.auth.security import create_access_token
from app.config import get_settings
from app.models import User

# RG-01 (CONTEXT.md §9): part of the Must-have smoke suite — `pytest -m regression`.
pytestmark = pytest.mark.regression

SIGNUP = {"email": "Ana@Example.com", "password": "correct horse", "name": "Ana"}


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_signup_creates_user_and_returns_token(client, db_session):
    """IT-01 / AC-1, FR-01, FR-03: signup persists a bcrypt-hashed user and issues a token."""
    response = client.post("/api/v1/auth/signup", json=SIGNUP)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["email"] == "ana@example.com"
    assert body["user"]["onboarding_completed"] is False

    user = db_session.scalar(select(User).where(User.email == "ana@example.com"))
    assert user is not None
    assert user.password_hash.startswith("$2b$")
    assert "correct horse" not in user.password_hash

    me = client.get("/api/v1/auth/me", headers=auth(body["access_token"]))
    assert me.status_code == 200
    assert me.json()["id"] == str(user.id)


def test_signup_duplicate_email_409(client):
    """IT-01 / AC-1, FR-01: the same email (any case) cannot be registered twice."""
    assert client.post("/api/v1/auth/signup", json=SIGNUP).status_code == 201
    response = client.post("/api/v1/auth/signup", json={**SIGNUP, "email": "ana@example.com"})
    assert response.status_code == 409
    assert "already" in response.json()["detail"].lower()


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "not-an-email", "password": "correct horse"},
        {"email": "ana@example.com", "password": "short"},
    ],
)
def test_signup_invalid_input_422(client, payload):
    """IT-01 / AC-1, FR-01: invalid email or a password under 8 chars is rejected with 422."""
    assert client.post("/api/v1/auth/signup", json=payload).status_code == 422


def test_login_ok(client):
    """IT-01 / AC-2, FR-01: correct credentials return a token envelope."""
    client.post("/api/v1/auth/signup", json=SIGNUP)
    response = client.post(
        "/api/v1/auth/login", json={"email": "ana@example.com", "password": "correct horse"}
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["token_type"] == "bearer"
    assert client.get("/api/v1/auth/me", headers=auth(body["access_token"])).status_code == 200


@pytest.mark.parametrize(
    "credentials",
    [
        {"email": "ana@example.com", "password": "wrong password"},
        {"email": "nobody@example.com", "password": "correct horse"},
    ],
)
def test_login_bad_credentials_401_same_message(client, credentials):
    """IT-01 / AC-2, FR-01: wrong password and unknown email fail identically (no enumeration)."""
    client.post("/api/v1/auth/signup", json=SIGNUP)
    response = client.post("/api/v1/auth/login", json=credentials)
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"


def test_login_inactive_account_401(client, db_session):
    """IT-01 / AC-2, AC-4: a deactivated account can neither log in nor use an old token."""
    token = client.post("/api/v1/auth/signup", json=SIGNUP).json()["access_token"]
    user = db_session.scalar(select(User).where(User.email == "ana@example.com"))
    user.active = False
    db_session.flush()

    login = client.post(
        "/api/v1/auth/login", json={"email": "ana@example.com", "password": "correct horse"}
    )
    assert login.status_code == 401
    assert client.get("/api/v1/auth/me", headers=auth(token)).status_code == 401


def test_me_without_token_401(client):
    """IT-01 / AC-4, FR-04, NFR-06: missing token → 401 with WWW-Authenticate: Bearer."""
    response = client.get("/api/v1/auth/me")
    assert response.status_code == 401
    assert response.headers["www-authenticate"].startswith("Bearer")


def test_me_with_invalid_token_401(client):
    """IT-01 / AC-4, FR-04: a token for a user that does not exist is rejected."""
    token = create_access_token(uuid.uuid4(), get_settings())
    assert client.get("/api/v1/auth/me", headers=auth(token)).status_code == 401


def test_preference_options_lists_catalogues(client):
    """IT-01 / AC-5, FR-02: the survey options are served by the API (tap-only, NFR-09)."""
    token = client.post("/api/v1/auth/signup", json=SIGNUP).json()["access_token"]
    response = client.get("/api/v1/auth/preference-options", headers=auth(token))
    assert response.status_code == 200
    body = response.json()
    assert {"value": "vegan", "label": "Vegan"} in body["restrictions"]
    assert {"value": "lose_weight", "label": "Lose weight"} in body["goals"]


def test_preferences_stored_and_onboarding_completed(client, db_session):
    """IT-01 / AC-5, FR-02: restrictions and goals are stored and onboarding is marked done."""
    token = client.post("/api/v1/auth/signup", json=SIGNUP).json()["access_token"]
    response = client.put(
        "/api/v1/auth/preferences",
        json={"restrictions": ["vegan", "nut_allergy"], "goals": ["lose_weight"]},
        headers=auth(token),
    )
    assert response.status_code == 200, response.text
    assert response.json()["onboarding_completed"] is True
    assert response.json()["restrictions"] == ["nut_allergy", "vegan"]

    user = db_session.scalar(select(User).where(User.email == "ana@example.com"))
    assert user.restrictions == ["nut_allergy", "vegan"]
    assert user.goals == ["lose_weight"]
    assert user.onboarding_completed is True


def test_preferences_unknown_value_422(client):
    """IT-01 / AC-5, NFR-09: free-text values outside the catalogue are rejected."""
    token = client.post("/api/v1/auth/signup", json=SIGNUP).json()["access_token"]
    response = client.put(
        "/api/v1/auth/preferences",
        json={"restrictions": ["free text"], "goals": []},
        headers=auth(token),
    )
    assert response.status_code == 422


def test_token_of_other_user_cannot_be_forged_by_sub(client):
    """IT-01 / SC-01 prep: an unsigned token naming another user's id is rejected."""
    client.post("/api/v1/auth/signup", json=SIGNUP)
    forged = jwt.encode({"sub": str(uuid.uuid4())}, "", algorithm="none")
    assert client.get("/api/v1/auth/me", headers=auth(forged)).status_code == 401
