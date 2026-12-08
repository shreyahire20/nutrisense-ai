"""WP5-T07 – verifies AC-11 of specs/NUTRI-13.md (FR-19, FR-20, NFR-11): the Gemini wrapper's
`extract_diet_plan` sends text or PDF bytes, parses the structured answer into a
DietPlanExtraction and wraps every failure in GeminiError."""

import pytest

from app.integrations.gemini import (
    DietPlanExtraction,
    GeminiError,
    GoogleGeminiClient,
    RestrictionKind,
)

GOOD_JSON = (
    '{"meal_slots": [{"name": "Breakfast", "time_hint": "7:30",'
    ' "items": [{"text": "oats 60 g", "confidence": 0.9}], "confidence": 0.95}],'
    ' "targets": [{"name": "calories", "value": 1800, "unit": "kcal", "confidence": 0.9}],'
    ' "restrictions": [{"text": "no peanuts", "kind": "allergy", "confidence": 0.98}]}'
)


@pytest.fixture
def gemini(monkeypatch):
    client = GoogleGeminiClient(api_key="test-key", model="gemini-test", timeout_seconds=1)
    monkeypatch.setattr(client, "RETRY_DELAY_SECONDS", 0)
    calls: list[tuple] = []

    def patch(*results):
        queue = list(results)

        async def fake_generate(prompt, payload, mime_type, schema):
            calls.append((prompt, payload, mime_type, schema))
            result = queue.pop(0) if len(queue) > 1 else queue[0]
            if isinstance(result, Exception):
                raise result
            return result

        monkeypatch.setattr(client, "_generate", fake_generate)
        return calls

    return client, patch


async def test_gemini_extract_diet_plan_parses_structured_response(gemini):
    client, patch = gemini
    patch(GOOD_JSON)
    plan = await client.extract_diet_plan(b"Breakfast: oats", "text/plain")
    assert isinstance(plan, DietPlanExtraction)
    assert plan.meal_slots[0].name == "Breakfast"
    assert plan.meal_slots[0].items[0].text == "oats 60 g"
    assert plan.targets[0].value == 1800
    assert plan.restrictions[0].kind is RestrictionKind.allergy


async def test_gemini_extract_sends_text_as_string_part(gemini):
    """AC-3: a text-layer document goes to Gemini as text, with the extraction schema."""
    client, patch = gemini
    calls = patch(GOOD_JSON)
    await client.extract_diet_plan(b"Breakfast: oats", "text/plain")
    ((prompt, payload, mime_type, schema),) = calls
    assert "diet plan" in prompt.lower()
    assert payload == "Breakfast: oats"
    assert mime_type == "text/plain"
    assert schema is DietPlanExtraction


async def test_gemini_extract_sends_pdf_bytes_part(gemini):
    """AC-4 / IT-04: a scanned document goes to Gemini as the PDF bytes (multimodal)."""
    client, patch = gemini
    calls = patch(GOOD_JSON)
    await client.extract_diet_plan(b"%PDF-1.4 scan", "application/pdf")
    assert calls[0][1] == b"%PDF-1.4 scan"
    assert calls[0][2] == "application/pdf"


async def test_gemini_extract_unknown_restriction_kind_becomes_other(gemini):
    client, patch = gemini
    patch(
        '{"meal_slots": [], "targets": [],'
        ' "restrictions": [{"text": "prefer organic", "kind": "preference", "confidence": 0.5}]}'
    )
    plan = await client.extract_diet_plan(b"x", "text/plain")
    assert plan.restrictions[0].kind is RestrictionKind.other


@pytest.mark.parametrize(
    "failure",
    [
        TimeoutError("deadline"),
        RuntimeError("quota"),
        "not json",
        "",
        None,
        '{"meal_slots": [{"name": "", "items": [], "confidence": 2}]}',
    ],
    ids=["timeout", "sdk-error", "not-json", "empty", "none", "schema-violation"],
)
async def test_gemini_extract_diet_plan_wraps_sdk_errors(gemini, failure):
    client, patch = gemini
    patch(failure)
    with pytest.raises(GeminiError):
        await client.extract_diet_plan(b"x", "text/plain")


class TransientError(Exception):
    code = 429


async def test_gemini_extract_retries_once_on_transient_error(gemini):
    client, patch = gemini
    calls = patch(TransientError("busy"), GOOD_JSON)
    plan = await client.extract_diet_plan(b"x", "text/plain")
    assert len(calls) == 2 and plan.targets
