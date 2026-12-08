"""Fakes shared by the meal-photo tests (AC-9: the flow depends only on the two protocols)."""

import asyncio

from app.integrations.gemini import DetectedFood, GeminiError
from app.integrations.usda import UsdaError
from app.meal_photo.portion import Nutrition
from app.nutrition_lookup.service import FoodRecord, LookupResult

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64

PLATE = [
    DetectedFood(
        label="grilled chicken",
        confidence=0.92,
        portion_size="medium",
        alternatives=["roast turkey"],
    ),
    DetectedFood(label="white rice", confidence=0.6, portion_size="large"),
    DetectedFood(
        label="tofu", confidence=0.35, portion_size="small", alternatives=["paneer", "feta"]
    ),
]


class FakeGemini:
    def __init__(self, items=None, error: Exception | None = None):
        self.items = PLATE if items is None else items
        self.error = error
        self.calls: list[tuple[bytes, str]] = []

    async def identify_food(self, image: bytes, mime_type: str):
        self.calls.append((image, mime_type))
        if self.error:
            raise self.error
        return list(self.items)

    async def extract_diet_plan(self, document: bytes, mime_type: str):
        raise NotImplementedError


class FakeLookup:
    """Knows one food; everything else is "not_found". `status` forces an outcome for every
    label (e.g. "unavailable" to simulate a USDA outage); `delay` simulates network latency so
    the concurrency of confirm can be measured (NUTRI-12 AC-5, AC-7)."""

    RECORDS = {
        "grilled chicken": FoodRecord(
            food_db_ref="fdc:171077",
            label="Chicken, broilers or fryers, breast, grilled",
            serving_g=100,
            serving_label="100 g",
            nutrition=Nutrition(calories=165, protein_g=31, carbs_g=0, fat_g=3.6),
        )
    }

    def __init__(self, status: str | None = None, delay: float = 0):
        self.status = status
        self.delay = delay
        self.calls: list[str] = []

    async def lookup(self, label: str) -> LookupResult:
        self.calls.append(label)
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.status:
            return LookupResult(None, self.status)
        record = self.RECORDS.get(label.lower())
        return LookupResult(record, "found") if record else LookupResult(None, "not_found")

    async def search(self, label: str) -> list[FoodRecord]:
        if self.status == "unavailable":
            raise UsdaError("down")
        record = self.RECORDS.get(label.lower())
        return [record] if record else []


def failing_gemini() -> FakeGemini:
    return FakeGemini(error=GeminiError("timeout"))
