"""Verifies AC-3, AC-4, AC-5 of specs/NUTRI-17.md (NFR-06, NFR-07): the production stack is
configured to fail rather than to run insecurely.

A deployment file is the one artefact nobody runs tests against and everybody trusts. These
assertions are cheap and they catch the failure that matters: a stack that starts happily with
no encryption key, a wildcard CORS policy, or the dev server in production.
"""

import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
PROD_COMPOSE = ROOT / "docker-compose.prod.yml"
PROD_DOCKERFILE = ROOT / "frontend" / "Dockerfile.prod"
API_DOCKERFILE = ROOT / "backend" / "Dockerfile"
ENV_EXAMPLE = ROOT / ".env.prod.example"


@pytest.fixture(scope="module")
def compose() -> dict:
    return yaml.safe_load(PROD_COMPOSE.read_text())


@pytest.fixture(scope="module")
def compose_text() -> str:
    return PROD_COMPOSE.read_text()


def env_of(compose: dict, service: str) -> dict:
    return compose["services"][service].get("environment", {})


# ---- Required secrets (AC-3, AC-4) ----


REQUIRED = [
    ("api", "JWT_SECRET"),
    ("api", "UPLOAD_ENCRYPTION_KEY"),
    ("api", "GEMINI_API_KEY"),
    ("db", "POSTGRES_PASSWORD"),
    ("db", "POSTGRES_USER"),
    ("db", "POSTGRES_DB"),
]


@pytest.mark.parametrize(("service", "variable"), REQUIRED)
def test_every_secret_is_required_not_defaulted(compose, service, variable):
    """AC-3, AC-4: `${VAR:?message}` stops the deployment; `${VAR:-default}` hides the problem."""
    value = env_of(compose, service)[variable]
    assert ":?" in value, f"{service}.{variable} has a default: {value!r}"
    assert ":-" not in value, f"{service}.{variable} has a default: {value!r}"


def test_the_encryption_key_failure_message_says_why(compose):
    """NFR-07: whoever hits this at 2 a.m. should not have to read the compose file."""
    message = env_of(compose, "api")["UPLOAD_ENCRYPTION_KEY"]
    assert "NFR-07" in message or "encrypt" in message.lower()


def test_uploads_are_on_a_named_volume_not_the_container_filesystem(compose):
    """NFR-07, NFR-12: uploads must survive a redeploy, or deleting them means nothing."""
    volumes = compose["services"]["api"]["volumes"]
    assert any(v.startswith("uploads:") for v in volumes), volumes


# ---- CORS and exposure (NFR-06) ----


def test_cors_is_the_deployment_origin_and_never_a_wildcard(compose):
    """AC-4, NFR-06."""
    cors = env_of(compose, "api")["CORS_ORIGINS"]
    assert "*" not in cors, cors
    assert "PUBLIC_HOSTNAME" in cors
    assert "https://" in cors


def test_the_database_publishes_no_port(compose):
    """CONTEXT.md §7: only the API talks to the database. A published 5432 on a public VM is
    the single most common way a stack like this gets breached."""
    assert "ports" not in compose["services"]["db"], compose["services"]["db"].get("ports")


def test_only_the_web_container_is_published(compose):
    published = {
        name: service.get("ports")
        for name, service in compose["services"].items()
        if service.get("ports")
    }
    assert set(published) == {"web"}, published
    # Container-side ports are fixed at 80/443; the host side is overridable for local checks.
    container_ports = sorted(entry.rsplit(":", 1)[-1] for entry in published["web"])
    assert container_ports == ["443", "80"], published["web"]


# ---- Resilience ----


@pytest.mark.parametrize("service", ["db", "api", "web"])
def test_every_service_restarts_on_failure(compose, service):
    assert compose["services"][service]["restart"] == "unless-stopped"


@pytest.mark.parametrize("service", ["db", "api"])
def test_the_stateful_services_have_healthchecks(compose, service):
    assert "healthcheck" in compose["services"][service]


def test_the_api_waits_for_a_healthy_database(compose):
    assert compose["services"]["api"]["depends_on"]["db"]["condition"] == "service_healthy"


# ---- Images (AC-5) ----


def test_the_production_frontend_serves_a_static_build(compose):
    """AC-5: the dev server must not reach production."""
    build = compose["services"]["web"]["build"]
    assert build["dockerfile"] == "Dockerfile.prod"

    dockerfile = PROD_DOCKERFILE.read_text()
    assert "npm run build" in dockerfile
    assert "npm run dev" not in dockerfile
    # A second stage that is not node: the build tools do not ship.
    stages = re.findall(r"^FROM (\S+)", dockerfile, re.MULTILINE)
    assert len(stages) >= 2, stages
    assert not stages[-1].startswith("node"), stages


def test_the_api_image_applies_migrations_before_serving():
    """AC-5, NFR-13: a deployment can never serve against an out-of-date schema."""
    dockerfile = API_DOCKERFILE.read_text()
    assert "alembic upgrade head" in dockerfile
    command = dockerfile[dockerfile.index("alembic upgrade head") :]
    assert command.index("uvicorn") > 0, "migrations must run before uvicorn starts"


def test_the_dev_compose_is_not_the_production_one():
    """They are separate files on purpose; a reader must not mistake one for the other."""
    dev = yaml.safe_load((ROOT / "docker-compose.yml").read_text())
    assert "ports" in dev["services"]["db"], "the dev stack publishes the db; production must not"


# ---- The example environment file (AC-3) ----


def test_the_env_example_lists_every_required_variable():
    text = ENV_EXAMPLE.read_text()
    for _, variable in REQUIRED:
        assert f"{variable}=" in text, variable
    assert "PUBLIC_HOSTNAME=" in text


def test_the_env_example_ships_no_real_secrets():
    """An example file with a value in it is how keys end up in git history."""
    text = ENV_EXAMPLE.read_text()
    for line in text.splitlines():
        if line.startswith(("JWT_SECRET", "UPLOAD_ENCRYPTION_KEY", "GEMINI_API_KEY")):
            _, _, value = line.partition("=")
            assert value.strip() == "", line


def test_the_env_example_says_how_to_generate_each_secret():
    """NFR-07: a key someone invents by hand is not a key."""
    text = ENV_EXAMPLE.read_text()
    assert "openssl rand" in text
    assert "Fernet.generate_key()" in text
