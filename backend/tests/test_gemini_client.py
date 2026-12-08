"""WP3-T03 – verifies AC-9 of specs/NUTRI-11.md (FR-06, NFR-11): the Gemini wrapper turns the
SDK's structured JSON into DetectedFood items and wraps every SDK failure in GeminiError."""

import pytest

from app.integrations.gemini import DetectedFood, GeminiError, GoogleGeminiClient
from app.meal_photo.portion import PortionSize


class TransientError(Exception):
    """Shape of google.genai's ServerError for a 503 'high demand' answer."""

    code = 503


@pytest.fixture
def gemini(monkeypatch):
    client = GoogleGeminiClient(api_key="test-key", model="gemini-test", timeout_seconds=1)
    monkeypatch.setattr(client, "RETRY_DELAY_SECONDS", 0)
    calls: list[tuple[bytes, str]] = []

    def patch(*results):
        queue = list(results)

        async def fake_generate(prompt, image: bytes, mime_type: str, schema):
            calls.append((image, mime_type))
            result = queue.pop(0) if len(queue) > 1 else queue[0]
            if isinstance(result, Exception):
                raise result
            return result

        monkeypatch.setattr(client, "_generate", fake_generate)
        return calls

    return client, patch


async def test_gemini_client_parses_structured_response(gemini):
    """WP3-T03 / AC-2, AC-9: JSON from the structured-output call becomes DetectedFood items."""
    client, patch = gemini
    calls = patch(
        '{"items": [{"label": "rice", "confidence": 0.9, "portion_size": "large",'
        ' "alternatives": ["quinoa"]},'
        ' {"label": "tofu", "confidence": 0.4}]}'
    )
    items = await client.identify_food(b"img", "image/png")
    assert calls == [(b"img", "image/png")]
    assert items == [
        DetectedFood(
            label="rice", confidence=0.9, portion_size=PortionSize.large, alternatives=["quinoa"]
        ),
        DetectedFood(label="tofu", confidence=0.4),
    ]


@pytest.mark.parametrize(
    "failure",
    [
        TimeoutError("deadline"),
        RuntimeError("quota"),
        "not json",
        "",
        None,
        '{"items": [{"label": "x", "confidence": 7}]}',
    ],
    ids=["timeout", "sdk-error", "not-json", "empty", "none", "schema-violation"],
)
async def test_gemini_client_wraps_sdk_errors(gemini, failure):
    """WP3-T03 / AC-8, AC-9: timeouts, SDK errors and bad payloads all surface as GeminiError."""
    client, patch = gemini
    patch(failure)
    with pytest.raises(GeminiError):
        await client.identify_food(b"img", "image/jpeg")


async def test_gemini_client_retries_once_on_transient_error(gemini):
    """WP3-T03 / AC-8, TR-03: a 503 'high demand' answer is retried once, then succeeds."""
    client, patch = gemini
    calls = patch(
        TransientError("high demand"), '{"items": [{"label": "rice", "confidence": 0.9}]}'
    )
    items = await client.identify_food(b"img", "image/jpeg")
    assert len(calls) == 2
    assert items[0].label == "rice"


async def test_gemini_client_gives_up_after_second_transient_error(gemini):
    """WP3-T03 / AC-8: two transient failures in a row surface as GeminiError (no retry storm)."""
    client, patch = gemini
    calls = patch(TransientError("high demand"), TransientError("still busy"))
    with pytest.raises(GeminiError):
        await client.identify_food(b"img", "image/jpeg")
    assert len(calls) == 2


def test_thinking_level_is_optional(monkeypatch):
    """AC-8: an empty GEMINI_THINKING_LEVEL sends no thinking config (older models reject it)."""
    from app.config import get_settings
    from app.meal_photo.dependencies import get_gemini_client

    monkeypatch.setenv("GEMINI_API_KEY", "k" * 10)
    get_settings.cache_clear()
    assert get_gemini_client(get_settings())._thinking_level == ""
    monkeypatch.setenv("GEMINI_THINKING_LEVEL", "minimal")
    get_settings.cache_clear()
    assert get_gemini_client(get_settings())._thinking_level == "minimal"
