"""Google Gemini multimodal integration (CONTEXT.md §7, NFR-11).

The only module that imports `google.genai`. Meal Photo Service uses `identify_food` (FR-06,
FR-12); Diet Plan Parser uses `extract_diet_plan` (FR-19, FR-20). Callers depend on the
`GeminiClient` protocol so the vendor can be swapped and tests can substitute a fake.
"""

import asyncio
import enum
import logging
from typing import Protocol, TypeVar

from pydantic import BaseModel, Field, ValidationError, field_validator

from app.meal_photo.portion import PortionSize

log = logging.getLogger(__name__)


class DetectedFood(BaseModel):
    """One distinct food on the plate as reported by the vision model (FR-06, FR-12)."""

    label: str = Field(min_length=1, max_length=120)
    confidence: float = Field(ge=0, le=1)
    portion_size: PortionSize = PortionSize.medium
    alternatives: list[str] = Field(default_factory=list, max_length=3)


class FoodIdentification(BaseModel):
    items: list[DetectedFood]


class RestrictionKind(enum.StrEnum):
    """How strict an extracted restriction is (FR-19); allergies are the safety-critical kind
    (TR-02) so the review screen can call them out."""

    avoid = "avoid"
    limit = "limit"
    allergy = "allergy"
    other = "other"


class ExtractedItem(BaseModel):
    """One food or instruction inside a meal slot, as written in the plan."""

    text: str = Field(min_length=1, max_length=200)
    confidence: float = Field(ge=0, le=1)


class ExtractedSlot(BaseModel):
    """One named meal or time of day in the plan (FR-19)."""

    name: str = Field(min_length=1, max_length=120)
    time_hint: str | None = Field(default=None, max_length=40)
    items: list[ExtractedItem] = Field(default_factory=list)
    confidence: float = Field(ge=0, le=1)


class ExtractedTarget(BaseModel):
    """A quantified daily target such as calories 1800 kcal or protein 110 g."""

    name: str = Field(min_length=1, max_length=60)
    value: float = Field(ge=0)
    unit: str = Field(default="", max_length=20)
    confidence: float = Field(ge=0, le=1)


class ExtractedRestriction(BaseModel):
    """An avoid / limit / allergy statement from the plan."""

    text: str = Field(min_length=1, max_length=200)
    kind: RestrictionKind = RestrictionKind.other
    confidence: float = Field(ge=0, le=1)

    @field_validator("kind", mode="before")
    @classmethod
    def _unknown_kind_is_other(cls, value: object) -> object:
        # The model occasionally invents a kind; keep the rule rather than dropping the plan.
        if isinstance(value, str) and value not in RestrictionKind.__members__:
            return RestrictionKind.other
        return value


class DietPlanExtraction(BaseModel):
    """Structured output of a diet-plan PDF (FR-19): rules, never free text."""

    meal_slots: list[ExtractedSlot] = Field(default_factory=list)
    targets: list[ExtractedTarget] = Field(default_factory=list)
    restrictions: list[ExtractedRestriction] = Field(default_factory=list)


class GeminiError(Exception):
    """Any failure talking to Gemini or parsing its answer; the API maps it to 503."""


class GeminiClient(Protocol):
    async def identify_food(self, image: bytes, mime_type: str) -> list[DetectedFood]:
        """Return detected items, each with a label and a confidence score (FR-06, NFR-05)."""
        ...

    async def extract_diet_plan(self, document: bytes, mime_type: str) -> DietPlanExtraction:
        """Return structured targets and restrictions from a diet plan (FR-19, FR-20).
        `text/plain` sends the plan's extracted text; `application/pdf` sends the document
        itself for multimodal reading of scanned plans."""
        ...


IDENTIFY_FOOD_PROMPT = """You are a nutrition assistant looking at a photo of a meal.
List every distinct food or drink you can see as a separate item. For each item give:
- label: a short common name (e.g. "grilled chicken breast", "white rice", "broccoli").
- confidence: your certainty from 0 to 1 that the label is correct. Be honest: use values
  below 0.6 when the food is partly hidden, blurry, or could be several things.
- portion_size: "small", "medium" or "large" judged from how much of the plate the item
  covers, where "medium" is one typical serving.
- alternatives: up to 3 other plausible names if it could be something else, else an empty list.
Do not invent calories or nutrients. If there is no food in the photo return an empty list."""

EXTRACT_PLAN_PROMPT = """You are a nutrition assistant reading a diet plan written by a
nutritionist for one patient. Extract its rules as structured data. Do not invent anything
that the plan does not say.
- meal_slots: one entry per named meal or time of day (e.g. "Breakfast", "Mid-morning snack",
  "Dinner"), in the order they appear. name is the meal's name; time_hint is the time or
  time-of-day text if given (else null); items lists each food, portion or instruction for
  that meal as written (e.g. "oats 60 g with skimmed milk"), one entry per food.
- targets: only daily targets the plan quantifies (calories, protein, carbohydrates, fat,
  fibre, water, sodium, ...). name is a short lowercase noun, value a number, unit the unit
  as written (kcal, g, ml, l, mg).
- restrictions: every statement telling the patient to avoid, limit or exclude something,
  including allergies. kind is "allergy" for allergies and intolerances, "avoid" for foods
  to exclude entirely, "limit" for foods to reduce, else "other".
Give every entry a confidence from 0 to 1 that you read it correctly. Be honest: use values
below 0.6 for anything unclear, ambiguous or partly illegible."""

TModel = TypeVar("TModel", bound=BaseModel)


class GoogleGeminiClient:
    """Production `GeminiClient` backed by the google-genai SDK with structured JSON output."""

    # One retry after a transient "high demand" answer from Google (TR-03); anything slower
    # than that belongs to the user-facing "try again" path.
    RETRY_DELAY_SECONDS = 1.0

    def __init__(
        self, api_key: str, model: str, timeout_seconds: float, thinking_level: str = ""
    ) -> None:
        from google import genai
        from google.genai import types

        self._types = types
        self._model = model
        self._thinking_level = thinking_level
        self._client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=int(timeout_seconds * 1000)),
        )

    async def _generate(
        self, prompt: str, payload: bytes | str, mime_type: str, schema: type[BaseModel]
    ) -> str | None:
        """One structured-output call. `payload` is a text part when it is a string, else a
        binary part of `mime_type` (image or PDF)."""
        types = self._types
        config = types.GenerateContentConfig(
            response_mime_type="application/json",
            response_schema=schema,
            temperature=0.2,
        )
        if self._thinking_level:
            config.thinking_config = types.ThinkingConfig(thinking_level=self._thinking_level)
        part = (
            payload
            if isinstance(payload, str)
            else types.Part.from_bytes(data=payload, mime_type=mime_type)
        )
        response = await self._client.aio.models.generate_content(
            model=self._model, contents=[prompt, part], config=config
        )
        return response.text

    @staticmethod
    def _is_transient(exc: Exception) -> bool:
        return getattr(exc, "code", None) in (429, 503, 504)

    async def _structured(
        self, prompt: str, payload: bytes | str, mime_type: str, schema: type[TModel]
    ) -> TModel:
        try:
            try:
                text = await self._generate(prompt, payload, mime_type, schema)
            except Exception as exc:
                if not self._is_transient(exc):
                    raise
                log.info("Gemini transient error %s; retrying once", exc)
                await asyncio.sleep(self.RETRY_DELAY_SECONDS)
                text = await self._generate(prompt, payload, mime_type, schema)
        except Exception as exc:  # SDK raises many types; all mean "no answer" to the caller
            log.warning("Gemini %s failed: %s: %s", schema.__name__, type(exc).__name__, exc)
            raise GeminiError(f"{type(exc).__name__}: {exc}") from exc
        if not text:
            raise GeminiError("empty response from Gemini")
        try:
            return schema.model_validate_json(text)
        except ValidationError as exc:
            log.warning("Gemini %s returned unparseable JSON: %s", schema.__name__, exc)
            raise GeminiError("unparseable response from Gemini") from exc

    async def identify_food(self, image: bytes, mime_type: str) -> list[DetectedFood]:
        result = await self._structured(IDENTIFY_FOOD_PROMPT, image, mime_type, FoodIdentification)
        return result.items

    async def extract_diet_plan(self, document: bytes, mime_type: str) -> DietPlanExtraction:
        payload: bytes | str = document
        if mime_type == "text/plain":
            payload = document.decode("utf-8", errors="replace")
        return await self._structured(EXTRACT_PLAN_PROMPT, payload, mime_type, DietPlanExtraction)
