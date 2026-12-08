"""WP1-T01 – verifies AC-1 (Foundation): the API answers GET /health."""

from fastapi.testclient import TestClient

from app.main import create_app


def test_health_returns_ok():
    """WP1-T01 / AC-1: GET /health returns 200 with {"status": "ok"}."""
    with TestClient(create_app()) as client:
        response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
