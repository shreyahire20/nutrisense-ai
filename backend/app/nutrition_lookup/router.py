"""Nutrition Lookup endpoints (CONTEXT.md §7, FR-10): search the food database for a label so
a user can pick the record behind a corrected item. Sole caller of USDA via the service."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel

from app.auth.dependencies import CurrentUser
from app.integrations.usda import UsdaError
from app.nutrition_lookup.dependencies import get_nutrition_lookup
from app.nutrition_lookup.service import FoodRecord, NoopNutritionLookup, NutritionLookup

router = APIRouter(prefix="/api/v1/nutrition_lookup", tags=["nutrition_lookup"])


class SearchResponse(BaseModel):
    query: str
    results: list[FoodRecord]


@router.get("/search")
async def search_food(
    q: Annotated[str, Query(min_length=2, max_length=120)],
    user: CurrentUser,
    lookup: Annotated[NutritionLookup, Depends(get_nutrition_lookup)],
) -> SearchResponse:
    """AC-8: up to five candidate records for a label, per standard serving (FR-10)."""
    if isinstance(lookup, NoopNutritionLookup):
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "Nutrition lookup is not configured on this server.",
        )
    try:
        results = await lookup.search(q)
    except UsdaError:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "The food database is not reachable right now. Please try again.",
        ) from None
    return SearchResponse(query=q, results=results)
