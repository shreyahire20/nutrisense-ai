"""SC-01 – verifies AC-4 of specs/NUTRI-10.md (FR-04, NFR-06): every route except
/health, signup and login rejects requests without a valid token. Parametrised over the
OpenAPI schema so routes added by later work packages are covered automatically."""

import os
import uuid
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import create_app

# RG-01 (CONTEXT.md §9): part of the Must-have smoke suite — `pytest -m regression`.
pytestmark = pytest.mark.regression

PUBLIC_ROUTES = {
    ("GET", "/health"),
    ("POST", "/api/v1/auth/signup"),
    ("POST", "/api/v1/auth/login"),
}


def protected_routes() -> list[tuple[str, str]]:
    # Runs at collection time, before the autouse config fixture; provide the required env here.
    os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://u:p@localhost:5432/unused")
    os.environ.setdefault("JWT_SECRET", "collection-secret-collection-secret-0123")
    get_settings.cache_clear()
    with TestClient(create_app()) as client:
        paths = client.get("/openapi.json").json()["paths"]
    routes = [
        (method.upper(), path)
        for path, methods in paths.items()
        for method in methods
        if (method.upper(), path) not in PUBLIC_ROUTES
    ]
    assert routes, "expected at least one protected route"
    return routes


def _expired_token() -> str:
    past = datetime.now(UTC) - timedelta(minutes=1)
    return jwt.encode(
        {"sub": str(uuid.uuid4()), "iat": past - timedelta(hours=1), "exp": past},
        get_settings().jwt_secret,
        algorithm="HS256",
    )


@pytest.fixture(scope="module")
def anon_client():
    """No DB override: a protected route must be refused before any DB access happens."""
    with TestClient(create_app()) as client:
        yield client


def _example_path(path: str) -> str:
    return path.replace("{", "").replace("}", "")


@pytest.mark.parametrize(("method", "path"), protected_routes())
def test_every_protected_route_rejects_missing_token(anon_client, method, path):
    """SC-01 / AC-4, NFR-06: no Authorization header → 401 + WWW-Authenticate: Bearer."""
    response = anon_client.request(method, _example_path(path))
    assert response.status_code == 401, (method, path, response.text)
    assert response.headers["www-authenticate"].startswith("Bearer")


@pytest.mark.parametrize(
    "header",
    [
        "Basic dXNlcjpwYXNz",
        "Bearer not.a.jwt",
        "Token abc",
    ],
    ids=["basic-scheme", "malformed-jwt", "other-scheme"],
)
@pytest.mark.parametrize(("method", "path"), protected_routes())
def test_every_protected_route_rejects_bad_header(anon_client, method, path, header):
    """SC-01 / AC-4, FR-04: non-Bearer scheme or malformed token → 401."""
    response = anon_client.request(method, _example_path(path), headers={"Authorization": header})
    assert response.status_code == 401, (method, path, response.text)


@pytest.mark.parametrize(("method", "path"), protected_routes())
def test_every_protected_route_rejects_expired_token(anon_client, method, path):
    """SC-01 / AC-4, FR-04: expired token → 401."""
    response = anon_client.request(
        method, _example_path(path), headers={"Authorization": f"Bearer {_expired_token()}"}
    )
    assert response.status_code == 401, (method, path, response.text)
