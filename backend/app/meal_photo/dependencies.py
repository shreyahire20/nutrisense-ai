"""Injection points for the two service interfaces the meal pipeline uses (NFR-11, AC-9).
Tests override these with fakes. `get_nutrition_lookup` lives with its component
(app/nutrition_lookup/dependencies.py) and is re-exported here."""

from functools import lru_cache
from typing import Annotated

from fastapi import Depends, HTTPException, status

from app.config import Settings, get_settings
from app.integrations.gemini import GeminiClient
from app.nutrition_lookup.dependencies import get_nutrition_lookup


@lru_cache
def _gemini_client(
    api_key: str, model: str, timeout_seconds: float, thinking_level: str
) -> GeminiClient:
    from app.integrations.gemini import GoogleGeminiClient

    return GoogleGeminiClient(
        api_key=api_key,
        model=model,
        timeout_seconds=timeout_seconds,
        thinking_level=thinking_level,
    )


def get_gemini_client(settings: Annotated[Settings, Depends(get_settings)]) -> GeminiClient:
    if not settings.gemini_api_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="AI features are not configured on this server.",
        )
    return _gemini_client(
        settings.gemini_api_key,
        settings.gemini_model,
        settings.gemini_timeout_seconds,
        settings.gemini_thinking_level,
    )


__all__ = ["get_gemini_client", "get_nutrition_lookup"]
