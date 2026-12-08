"""FastAPI application factory."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth.dependencies import get_current_user
from app.auth.router import router as auth_router
from app.checklist_log.router import router as checklist_log_router
from app.config import get_settings
from app.diet_plan.router import router as diet_plan_router
from app.meal_photo.router import router as meal_photo_router
from app.nutrition_lookup.router import router as nutrition_lookup_router
from app.quick_tap.router import router as quick_tap_router

# Every router except auth is protected wholesale here (NFR-06), so routes added in WP3–WP6
# require a valid token without each work package having to remember it. Auth protects its
# own routes individually because signup/login must stay public.
PROTECTED_COMPONENT_ROUTERS = (
    meal_photo_router,
    diet_plan_router,
    nutrition_lookup_router,
    quick_tap_router,
    checklist_log_router,
)


log = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Fail fast with a clear validation error if required configuration is missing (AC-2)."""
    settings = get_settings()
    if not settings.upload_encryption_key:
        # NFR-07: acceptable locally, never in deployment. Say so loudly at startup rather
        # than letting a deployment quietly store photos and diet plans in the clear.
        log.warning(
            "UPLOAD_ENCRYPTION_KEY is not set: uploaded photos and PDFs are stored "
            "unencrypted. Set it before deploying (NFR-07)."
        )
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="NutriSense AI API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=get_settings().cors_origins,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(auth_router)
    for router in PROTECTED_COMPONENT_ROUTERS:
        app.include_router(router, dependencies=[Depends(get_current_user)])

    return app
