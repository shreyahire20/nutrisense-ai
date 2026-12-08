"""Nutrition Lookup service (CONTEXT.md §7, FR-10, NFR-02, NFR-11, TR-03).

The meal pipeline asks this interface for the food-database record behind a label and never
takes nutrition numbers from the vision model. `UsdaNutritionLookup` resolves labels through
USDA FoodData Central with an in-process TTL cache; `NoopNutritionLookup` is used when no
`USDA_API_KEY` is configured and answers "unavailable" so items are logged without nutrition.
"""

import asyncio
import re
import time
from collections import OrderedDict
from typing import Any, Literal, Protocol

from pydantic import BaseModel

from app.integrations.usda import UsdaClient, UsdaError
from app.meal_photo.portion import Nutrition

# FoodData Central nutrient ids, in preference order. Foundation foods carry no 1008 (Energy)
# but the Atwater-computed 2048 / 2047.
NUTRIENT_IDS: dict[str, tuple[int, ...]] = {
    "calories": (1008, 2048, 2047),
    "protein_g": (1003,),
    "carbs_g": (1005,),
    "fat_g": (1004,),
}
# Nutrient *numbers* (the older identifier the published OpenAPI spec uses) → nutrient ids
NUTRIENT_NUMBER_TO_ID: dict[str, int] = {
    "208": 1008,
    "957": 2047,
    "958": 2048,
    "203": 1003,
    "205": 1005,
    "204": 1004,
}
# A "medium" serving is the USDA household measure nearest DEFAULT_SERVING_G within this
# window (specs/NUTRI-12.md open question 2 and finding 15)
SERVING_MIN_G = 5.0
SERVING_MAX_G = 600.0
DEFAULT_SERVING_G = 100.0
# USDA's placeholder when a food has no named household measure; never shown to a user
UNNAMED_MEASURE = "quantity not specified"

LookupStatus = Literal["found", "not_found", "unavailable"]


class FoodRecord(BaseModel):
    """One food-database record: nutrition is per one standard (medium) serving."""

    food_db_ref: str
    label: str
    serving_g: float
    serving_label: str
    nutrition: Nutrition


class LookupResult(BaseModel):
    """`record` is None unless status is "found"; "unavailable" means the database could not
    be reached (NFR-10 message), "not_found" that it has no such food."""

    record: FoodRecord | None
    status: LookupStatus

    def __init__(self, record: FoodRecord | None = None, status: LookupStatus = "not_found"):
        super().__init__(record=record, status=status)


class NutritionLookup(Protocol):
    async def lookup(self, label: str) -> LookupResult:
        """Best matching record for a food label."""
        ...

    async def search(self, label: str) -> list[FoodRecord]:
        """Candidate records for a label (typed correction). Raises UsdaError when down."""
        ...


class NoopNutritionLookup:
    async def lookup(self, label: str) -> LookupResult:
        return LookupResult(None, "unavailable")

    async def search(self, label: str) -> list[FoodRecord]:
        return []


def normalise_label(label: str) -> str:
    return re.sub(r"\s+", " ", label).strip().casefold()


def _stem(word: str) -> str:
    """Crude singular form so "scrambled eggs" matches "Egg, whole, cooked, scrambled"."""
    return word[:-1] if len(word) > 3 and word.endswith("s") else word


def _words(text: str) -> list[str]:
    return [_stem(word) for word in re.findall(r"[a-z0-9]+", text.casefold())]


def rank_key(query_words: list[str], description: str, position: int) -> tuple[int, int, int, int]:
    """How well a candidate answers the label; lower is better.

    USDA relevance puts compound dishes first – searching "white rice" returns "Beans and
    white rice" ahead of "Rice, white, cooked, glutinous", and every logged item's nutrition
    traces to whichever record is chosen (FR-10). So candidates are ordered by: how many words
    of the label are missing, whether the description *starts* with one of them (dishes name
    their main ingredient first: "Beans and…", "Fried broccoli"), how many extra words it
    carries, and finally USDA's own order.
    """
    words = _words(description)
    missing = sum(1 for word in query_words if word not in words)
    head_mismatch = 0 if words and words[0] in query_words else 1
    extra = sum(1 for word in words if word not in query_words)
    return (missing, head_mismatch, extra, position)


def pick_serving(raw: dict[str, Any]) -> tuple[float, str]:
    """The standard ("medium") serving: the household measure closest to DEFAULT_SERVING_G.

    Taking USDA's first measure picks whatever the dataset happens to list first – for olive
    oil that is "1 cup" (224 g), i.e. 2016 kcal for one item. Closest-to-100 g keeps a plate
    of food plausible without hard-coding per-food rules.
    """
    candidates = [
        (float(grams), str(measure.get("disseminationText") or ""))
        for measure in raw.get("foodMeasures") or []
        if isinstance(grams := measure.get("gramWeight"), int | float)
        and SERVING_MIN_G <= grams <= SERVING_MAX_G
    ]
    if not candidates:
        return DEFAULT_SERVING_G, f"{DEFAULT_SERVING_G:g} g"
    grams, name = min(candidates, key=lambda pair: abs(pair[0] - DEFAULT_SERVING_G))
    if not name or name.casefold() == UNNAMED_MEASURE:
        name = f"{grams:g} g"
    return grams, name


def _nutrient_values(raw: dict[str, Any]) -> dict[int, float]:
    """Per-100 g values by nutrient id. The live search API sends {nutrientId, value}; the
    published spec describes {number, amount} – both are accepted."""
    values: dict[int, float] = {}
    for entry in raw.get("foodNutrients") or []:
        nutrient_id = entry.get("nutrientId")
        if not isinstance(nutrient_id, int):
            number = entry.get("nutrientNumber", entry.get("number"))
            nutrient_id = NUTRIENT_NUMBER_TO_ID.get(str(number)) if number is not None else None
        value = entry.get("value", entry.get("amount"))
        if isinstance(nutrient_id, int) and isinstance(value, int | float):
            values.setdefault(nutrient_id, float(value))
    return values


def parse_food(raw: dict[str, Any]) -> FoodRecord | None:
    """One search hit → per-serving record, or None when a macro is missing (AC-2)."""
    fdc_id, description = raw.get("fdcId"), raw.get("description")
    if fdc_id is None or not description:
        return None
    per_100g = _nutrient_values(raw)
    macros: dict[str, float] = {}
    for field, candidates in NUTRIENT_IDS.items():
        value = next((per_100g[i] for i in candidates if i in per_100g), None)
        if value is None:
            return None
        macros[field] = max(value, 0.0)
    serving_g, serving_label = pick_serving(raw)
    factor = serving_g / 100.0
    return FoodRecord(
        food_db_ref=f"fdc:{fdc_id}",
        label=str(description),
        serving_g=serving_g,
        serving_label=serving_label,
        nutrition=Nutrition(**{k: round(v * factor, 1) for k, v in macros.items()}),
    )


class TtlCache:
    """Small process-wide cache: insertion-ordered, bounded, entries expire after `ttl`."""

    def __init__(self, ttl_seconds: float, max_entries: int) -> None:
        self._ttl = ttl_seconds
        self._max = max_entries
        self._entries: OrderedDict[str, tuple[float, Any]] = OrderedDict()

    def get(self, key: str) -> tuple[bool, Any]:
        entry = self._entries.get(key)
        if entry is None:
            return False, None
        expires_at, value = entry
        if time.monotonic() >= expires_at:
            del self._entries[key]
            return False, None
        return True, value

    def set(self, key: str, value: Any) -> None:
        self._entries.pop(key, None)
        self._entries[key] = (time.monotonic() + self._ttl, value)
        while len(self._entries) > self._max:
            self._entries.popitem(last=False)


class UsdaNutritionLookup:
    def __init__(self, client: UsdaClient, cache: TtlCache, timeout_seconds: float) -> None:
        self._client = client
        self._cache = cache
        self._timeout = timeout_seconds

    async def _search_records(self, query: str) -> list[FoodRecord]:
        """Parseable candidates, best match first (see `rank_key`)."""
        foods = await asyncio.wait_for(self._client.search_food(query), self._timeout)
        records = [
            (record, position)
            for position, raw in enumerate(foods)
            if (record := parse_food(raw)) is not None
        ]
        query_words = _words(query)
        records.sort(key=lambda pair: rank_key(query_words, pair[0].label, pair[1]))
        return [record for record, _ in records]

    async def lookup(self, label: str) -> LookupResult:
        key = normalise_label(label)
        hit, cached = self._cache.get(key)
        if hit:
            return cached
        try:
            records = await self._search_records(key)
        except (UsdaError, TimeoutError):
            return LookupResult(None, "unavailable")
        result = LookupResult(records[0], "found") if records else LookupResult(None, "not_found")
        self._cache.set(key, result)
        return result

    async def search(self, label: str) -> list[FoodRecord]:
        key = normalise_label(label)
        try:
            records = await self._search_records(key)
        except TimeoutError as exc:
            raise UsdaError("USDA request timeout") from exc
        if records:
            self._cache.set(key, LookupResult(records[0], "found"))
        return records
