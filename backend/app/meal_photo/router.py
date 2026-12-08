"""Meal Photo Service endpoints (CONTEXT.md §7): analyze a photo, then confirm what was seen.

Confirmation-before-commit (FR-08, NFR-04): `analyze` stores only the photo file and returns
detections; the meal and its items are written by `confirm` alone, from what the user
reviewed. See specs/NUTRI-11.md.
"""

import asyncio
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
from app.integrations.gemini import GeminiClient, GeminiError
from app.meal_photo import storage
from app.meal_photo.confidence import confidence_band, is_selected
from app.meal_photo.dependencies import get_gemini_client, get_nutrition_lookup
from app.meal_photo.portion import MULTIPLIERS, Nutrition, scale, sum_nutrition
from app.meal_photo.schemas import (
    AnalyzedItem,
    AnalyzeResponse,
    ConfirmRequest,
    FoodItemOut,
    MealLogOut,
)
from app.models import FoodItem, MealLog
from app.models.enums import LinkedEntityType, MealSource, MealStatus
from app.nutrition_lookup.service import LookupStatus, NutritionLookup

router = APIRouter(prefix="/api/v1/meal_photo", tags=["meal_photo"])

ANALYSIS_FAILED = "We couldn't analyse this photo right now. Please try again."


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze_photo(
    file: UploadFile,
    user: CurrentUser,
    settings: Annotated[Settings, Depends(get_settings)],
    gemini: Annotated[GeminiClient, Depends(get_gemini_client)],
) -> AnalyzeResponse:
    """FR-05, FR-06, FR-07, FR-12: accept a JPEG/PNG/WebP and return one editable item per
    food with confidence, suggested portion and alternatives. Persists nothing but the file."""
    data = await file.read(settings.max_upload_bytes + 1)
    if len(data) > settings.max_upload_bytes:
        limit_mb = settings.max_upload_bytes // (1024 * 1024)
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"That photo is too large. Please use one under {limit_mb} MB.",
        )
    mime_type = storage.sniff_mime(data)
    if mime_type is None:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            "We can only read JPEG, PNG or WebP photos. Please choose another image.",
        )

    upload_dir = Path(settings.upload_dir)
    image_ref = storage.save_photo(upload_dir, user.id, data, mime_type)
    started = time.perf_counter()
    try:
        detected = await gemini.identify_food(data, mime_type)
    except GeminiError:
        storage.delete_photo(upload_dir, user.id, image_ref)
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, ANALYSIS_FAILED) from None
    analysis_ms = int((time.perf_counter() - started) * 1000)

    items = [
        AnalyzedItem(
            id=uuid.uuid4().hex,
            label=item.label,
            confidence=item.confidence,
            confidence_band=confidence_band(item.confidence),
            portion_size=item.portion_size,
            alternatives=item.alternatives,
            selected=is_selected(item.confidence),
        )
        for item in detected
    ]
    return AnalyzeResponse(image_ref=image_ref, analysis_ms=analysis_ms, items=items)


@router.post("/confirm", response_model=MealLogOut, status_code=status.HTTP_201_CREATED)
async def confirm_meal(
    payload: ConfirmRequest,
    user: CurrentUser,
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[Session, Depends(get_db)],
    lookup: Annotated[NutritionLookup, Depends(get_nutrition_lookup)],
) -> MealLogOut:
    """FR-08, FR-09, FR-11: persist exactly the items the user confirmed, with nutrition from
    the food database where a record exists (FR-10), as one confirmed, timestamped MealLog."""
    if storage.resolve_photo(Path(settings.upload_dir), user.id, payload.image_ref) is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Photo not found.")

    now = datetime.now(UTC)
    meal = MealLog(
        id=uuid.uuid4(),
        user_id=user.id,
        created_by=user.id,
        source=MealSource.photo,
        status=MealStatus.confirmed,
        image_ref=payload.image_ref,
        logged_at=payload.logged_at or now,
        confirmed_at=now,
    )
    # FR-10, NFR-02: every item's nutrition comes from the food database, looked up
    # concurrently so n items cost one round-trip; an outage degrades to "unavailable".
    started = time.perf_counter()
    results = await asyncio.gather(*(lookup.lookup(item.label) for item in payload.items))
    lookup_ms = int((time.perf_counter() - started) * 1000)
    nutritions: list[Nutrition | None] = []
    statuses: dict[uuid.UUID, LookupStatus] = {}
    for item, result in zip(payload.items, results, strict=True):
        record = result.record
        nutrition = scale(record.nutrition, item.portion_size) if record else None
        nutritions.append(nutrition)
        multiplier = MULTIPLIERS[item.portion_size]
        item_id = uuid.uuid4()
        statuses[item_id] = result.status
        meal.items.append(
            FoodItem(
                id=item_id,
                label=item.label,
                confidence=item.confidence,
                portion={
                    "size": item.portion_size.value,
                    "multiplier": multiplier,
                    "serving_g": record.serving_g if record else None,
                    "grams": round(record.serving_g * multiplier) if record else None,
                },
                nutrition=nutrition.model_dump() if nutrition else None,
                food_db_ref=record.food_db_ref if record else None,
            )
        )
    total = sum_nutrition(nutritions)
    meal.total_nutrition = total.model_dump() if total else None
    db.add(meal)
    db.commit()
    db.refresh(meal)
    return MealLogOut(
        id=meal.id,
        source=meal.source.value,
        status=meal.status.value,
        image_ref=meal.image_ref,
        logged_at=meal.logged_at,
        confirmed_at=meal.confirmed_at,
        total_nutrition=meal.total_nutrition,
        items=[FoodItemOut.from_stored(i, statuses[i.id]) for i in meal.items],
        lookup_ms=lookup_ms,
        message=unavailable_message(list(statuses.values()).count("unavailable")),
    )


def unavailable_message(count: int) -> str | None:
    """NFR-10: tell the user plainly when the food database could not be reached."""
    if count == 0:
        return None
    noun = "item" if count == 1 else "items"
    return (
        f"We couldn't look up nutrition for {count} {noun}. The meal is saved without those values."
    )


@router.delete("/meals/{meal_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_meal(
    meal_id: uuid.UUID,
    user: CurrentUser,
    settings: Annotated[Settings, Depends(get_settings)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """NFR-12: delete a logged meal, its items, its quick-tap answers and its stored photo.

    Scoped to the caller, so another user's meal is simply not found (SC-01). A photo that has
    already gone missing does not block the deletion — the user's data still goes.
    """
    meal = db.scalar(select(MealLog).where(MealLog.id == meal_id, MealLog.user_id == user.id))
    if meal is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Meal not found.")

    if meal.image_ref:
        storage.delete_photo(Path(settings.upload_dir), user.id, meal.image_ref)
    delete_quick_tap_responses(db, user.id, LinkedEntityType.meal_log, meal.id)
    db.delete(meal)  # FoodItem rows cascade
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
