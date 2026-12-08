"""Diet Plan Parser endpoints (CONTEXT.md §7): extract rules from a PDF, review, confirm.

Confirmation-before-commit (FR-21, NFR-04): `extract` stores only the PDF file and returns the
rules for review; the plan row and its checklist template are written by `confirm` alone,
from what the user edited. See specs/NUTRI-13.md.
"""

import time
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import CurrentUser
from app.common.deletion import delete_quick_tap_responses
from app.config import Settings, get_settings
from app.db import get_db
from app.diet_plan import service, storage
from app.diet_plan.checklist import build_template
from app.diet_plan.pdf_text import PdfError
from app.diet_plan.schemas import ConfirmRequest, DietPlanOut, ExtractResponse
from app.integrations.gemini import GeminiClient, GeminiError
from app.meal_photo.dependencies import get_gemini_client
from app.models import DietPlan
from app.models.enums import LinkedEntityType

router = APIRouter(prefix="/api/v1/diet_plan", tags=["diet_plan"])

EXTRACTION_FAILED = (
    "We couldn't read this diet plan right now. Please try again or upload a different PDF."
)


@router.post("/extract", response_model=ExtractResponse)
async def extract_plan(
    file: UploadFile,
    user: CurrentUser,
    settings: Annotated[Settings, Depends(get_settings)],
    gemini: Annotated[GeminiClient, Depends(get_gemini_client)],
) -> ExtractResponse:
    """FR-18, FR-19, FR-20: accept a PDF and return its rules as structured, confidence-scored
    data for side-by-side review. Persists nothing but the file."""
    data = await file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        limit_mb = settings.max_upload_bytes // (1024 * 1024)
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"That file is too large. Please use a PDF under {limit_mb} MB.",
        )
    if not storage.is_pdf(data):
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            "We can only read PDF diet plans. Please choose a PDF file.",
        )

    upload_dir = Path(settings.upload_dir)
    file_ref = storage.save_pdf(upload_dir, user.id, data)
    started = time.perf_counter()
    try:
        extraction, source = await service.extract(data, gemini)
    except (PdfError, GeminiError):
        storage.delete_pdf(upload_dir, user.id, file_ref)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, EXTRACTION_FAILED) from None
    extraction_ms = int((time.perf_counter() - started) * 1000)

    return ExtractResponse(
        file_ref=file_ref,
        source=source,
        extraction_ms=extraction_ms,
        meal_slots=service.shape_slots(extraction, source),
        targets=service.shape_targets(extraction, source),
        restrictions=service.shape_restrictions(extraction, source),
        warnings=service.warnings_for(source),
    )


def _plan_out(plan: DietPlan) -> DietPlanOut:
    return DietPlanOut(
        id=plan.id,
        source_file=plan.source_file,
        confirmed=plan.confirmed,
        confirmed_at=plan.confirmed_at,
        restrictions=plan.restrictions,
        daily_targets=plan.daily_targets,
        checklist_template=plan.checklist_template,
    )


@router.post("/confirm", response_model=DietPlanOut, status_code=status.HTTP_201_CREATED)
def confirm_plan(
    payload: ConfirmRequest,
    user: CurrentUser,
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[Session, Depends(get_db)],
) -> DietPlanOut:
    """FR-21, FR-22, FR-23: persist exactly the rules the user reviewed and edited as one
    confirmed DietPlan, and derive its recurring daily checklist template from them."""
    if storage.resolve_pdf(Path(settings.upload_dir), user.id, payload.file_ref) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Diet plan file not found.")

    now = datetime.now(UTC)
    plan = DietPlan(
        id=uuid.uuid4(),
        user_id=user.id,
        created_by=user.id,
        source_file=payload.file_ref,
        restrictions=[r.model_dump(mode="json") for r in payload.restrictions],
        daily_targets={"targets": [t.model_dump(mode="json") for t in payload.targets]},
        checklist_template=build_template(payload.meal_slots),
        confirmed=True,
        confirmed_at=now,
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return _plan_out(plan)


@router.get("/active", response_model=DietPlanOut)
def active_plan(user: CurrentUser, db: Annotated[Session, Depends(get_db)]) -> DietPlanOut:
    """AC-9: the caller's most recently confirmed plan (open question 1: latest = active)."""
    plan = db.scalar(
        select(DietPlan)
        .where(DietPlan.user_id == user.id, DietPlan.confirmed.is_(True))
        .order_by(DietPlan.confirmed_at.desc())
        .limit(1)
    )
    if plan is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No active diet plan yet.")
    return _plan_out(plan)


@router.delete("/plans/{plan_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_plan(
    plan_id: uuid.UUID,
    user: CurrentUser,
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """NFR-12: delete a diet plan, its checklist instances, its quick-tap answers and its PDF.

    Scoped to the caller, so another user's plan is simply not found (SC-01). A PDF that has
    already gone missing does not block the deletion — the user's data still goes.
    """
    plan = db.scalar(select(DietPlan).where(DietPlan.id == plan_id, DietPlan.user_id == user.id))
    if plan is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Diet plan not found.")

    if plan.source_file:
        storage.delete_pdf(Path(settings.upload_dir), user.id, plan.source_file)
    delete_quick_tap_responses(db, user.id, LinkedEntityType.diet_plan, plan.id)
    db.delete(plan)  # ChecklistInstance rows cascade
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
