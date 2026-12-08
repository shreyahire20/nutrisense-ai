"""Module-level ASGI app for hosts that import an `app` object instead of calling the factory
(Vercel's FastAPI runtime; see `[tool.vercel]` in pyproject.toml and docs/DEPLOYMENT-VERCEL.md).
The Docker image keeps using `uvicorn app.main:create_app --factory`."""

from app.main import create_app

app = create_app()
