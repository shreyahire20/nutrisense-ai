"""Injection point for the Nutrition Lookup service (NFR-11). One USDA-backed instance – and
so one cache – per process when USDA_API_KEY is set; the no-op lookup otherwise, so the API
starts without a key and items are simply logged without nutrition."""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from app.config import Settings, get_settings
from app.nutrition_lookup.service import NoopNutritionLookup, NutritionLookup


@lru_cache
def _usda_lookup(
    api_key: str, timeout_seconds: float, ttl_seconds: int, max_entries: int
) -> NutritionLookup:
    from app.integrations.usda import FoodDataCentralClient
    from app.nutrition_lookup.service import TtlCache, UsdaNutritionLookup

    return UsdaNutritionLookup(
        FoodDataCentralClient(api_key=api_key, timeout_seconds=timeout_seconds),
        TtlCache(ttl_seconds=ttl_seconds, max_entries=max_entries),
        timeout_seconds=timeout_seconds,
    )


def get_nutrition_lookup(settings: Annotated[Settings, Depends(get_settings)]) -> NutritionLookup:
    if not settings.usda_api_key:
        return NoopNutritionLookup()
    return _usda_lookup(
        settings.usda_api_key,
        settings.usda_timeout_seconds,
        settings.nutrition_cache_ttl_seconds,
        settings.nutrition_cache_max_entries,
    )
