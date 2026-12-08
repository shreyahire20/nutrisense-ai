"""WP4-T02, UT-01 extension, WP4-T03, WP4-T04 – verify AC-2, AC-3, AC-4, AC-5 of
specs/NUTRI-12.md (FR-07, FR-10, NFR-02, TR-03): parsing USDA hits into per-serving records,
the standard-serving rule, the in-process TTL cache and outage handling. The USDA client is a
fake; nothing touches the network."""

import asyncio
import json
from pathlib import Path

import pytest

from app.integrations.usda import UsdaError
from app.meal_photo.portion import Nutrition
from app.nutrition_lookup.service import (
    DEFAULT_SERVING_G,
    FoodRecord,
    LookupResult,
    TtlCache,
    UsdaNutritionLookup,
    normalise_label,
    parse_food,
    pick_serving,
)

FIXTURES = Path(__file__).parent / "fixtures"


def fixture(name: str) -> list[dict]:
    return json.loads((FIXTURES / f"usda_search_{name}.json").read_text())["foods"]


class FakeUsda:
    def __init__(self, foods=None, error: Exception | None = None, delay: float = 0):
        self.foods = foods if foods is not None else fixture("chicken")
        self.error = error
        self.delay = delay
        self.queries: list[str] = []

    async def search_food(self, query: str):
        self.queries.append(query)
        if self.delay:
            await asyncio.sleep(self.delay)
        if self.error:
            raise self.error
        return list(self.foods)

    async def get_nutrients(self, fdc_id: str):
        raise NotImplementedError


# --- AC-2: parse_food ----------------------------------------------------------------------


def test_parse_food_survey_hit():
    """WP4-T02 / AC-2, AC-3: fdc ref, description, four nutrients scaled to the first serving."""
    record = parse_food(fixture("chicken")[0])
    assert record == FoodRecord(
        food_db_ref="fdc:2646170",
        label="Chicken breast, grilled, no coating, skin not eaten",
        serving_g=118.0,
        serving_label="1 small breast",
        # per 100 g × 1.18
        nutrition=Nutrition(calories=186.4, protein_g=37.5, carbs_g=0, fat_g=3.9),
    )


def test_parse_food_foundation_energy_fallback():
    """WP4-T02 / AC-2: Foundation foods carry no nutrient 1008; 2048 is used (then 2047)."""
    record = parse_food(fixture("foundation_egg")[0])
    assert record is not None
    assert record.food_db_ref == "fdc:748967"
    assert record.serving_g == 50.3
    assert record.nutrition.calories == round(148 * 0.503, 1)


def test_parse_food_missing_nutrient_returns_none():
    """WP4-T02 / AC-2: a hit without one of the four macros is unusable."""
    assert parse_food(fixture("incomplete")[0]) is None


def test_parse_food_never_negative():
    """AC-2: a defensive clamp – USDA data errors must not produce negative macros."""
    raw = fixture("incomplete")[1]
    raw["foodNutrients"][3]["value"] = -3
    record = parse_food(raw)
    assert record is not None
    assert record.nutrition.fat_g == 0


# --- AC-3: standard serving ----------------------------------------------------------------


def test_pick_serving_closest_to_a_standard_serving():
    """UT-01 ext. / AC-3: the household measure nearest 100 g is the standard serving."""
    raw = {
        "foodMeasures": [
            {"disseminationText": "1 tsp", "gramWeight": 5},
            {"disseminationText": "1 cup", "gramWeight": 158},
            {"disseminationText": "1 large bowl", "gramWeight": 400},
        ]
    }
    assert pick_serving(raw) == (158.0, "1 cup")


def test_pick_serving_avoids_an_implausible_large_measure():
    """UT-01 ext. / AC-3: live on 2026-09-22 "olive oil" offered only "1 cup" (224 g) inside a
    20–600 g window, i.e. 2016 kcal for one logged item. A tablespoon is the sane serving."""
    raw = {
        "foodMeasures": [
            {"disseminationText": "1 cup", "gramWeight": 224},
            {"disseminationText": "1 tbsp", "gramWeight": 13.5},
        ]
    }
    assert pick_serving(raw) == (13.5, "1 tbsp")


def test_pick_serving_names_an_unnamed_measure_by_its_weight():
    """UT-01 ext. / AC-3: USDA's "Quantity not specified" placeholder is not shown to a user."""
    raw = {"foodMeasures": [{"disseminationText": "Quantity not specified", "gramWeight": 130}]}
    assert pick_serving(raw) == (130.0, "130 g")


def test_pick_serving_defaults_100g():
    """UT-01 ext. / AC-3: no usable measure → 100 g."""
    assert pick_serving({"foodMeasures": []}) == (DEFAULT_SERVING_G, "100 g")
    assert pick_serving({}) == (DEFAULT_SERVING_G, "100 g")
    assert pick_serving({"foodMeasures": [{"disseminationText": "1 pinch", "gramWeight": 1}]}) == (
        DEFAULT_SERVING_G,
        "100 g",
    )


def test_per_serving_conversion_with_default_serving():
    """UT-01 ext. / AC-3: with the 100 g default the values are the per-100 g values."""
    record = parse_food(fixture("incomplete")[1])
    assert record is not None
    assert record.serving_g == 100
    assert record.nutrition == Nutrition(calories=200, protein_g=10, carbs_g=20, fat_g=8)


# --- AC-4: cache ---------------------------------------------------------------------------


def test_normalise_label():
    assert normalise_label("  Grilled   CHICKEN ") == "grilled chicken"


def test_cache_hit_skips_client():
    """WP4-T03 / AC-4: second lookup of the same label makes no USDA call."""
    usda = FakeUsda()
    lookup = UsdaNutritionLookup(usda, TtlCache(ttl_seconds=60, max_entries=10), 1.0)

    first = asyncio.run(lookup.lookup("Grilled Chicken"))
    second = asyncio.run(lookup.lookup("grilled  chicken"))

    assert first.status == "found"
    assert first.record is not None and first.record.food_db_ref == "fdc:2646170"
    assert second == first
    assert usda.queries == ["grilled chicken"]


def test_cache_negative_result():
    """WP4-T03 / AC-4: "no such food" is cached too, protecting the request quota (TR-03)."""
    usda = FakeUsda(foods=[])
    lookup = UsdaNutritionLookup(usda, TtlCache(ttl_seconds=60, max_entries=10), 1.0)

    assert asyncio.run(lookup.lookup("unicorn steak")) == LookupResult(None, "not_found")
    assert asyncio.run(lookup.lookup("unicorn steak")) == LookupResult(None, "not_found")
    assert usda.queries == ["unicorn steak"]


def test_lookup_takes_first_parseable_hit():
    """WP4-T02 / AC-2: an incomplete first hit is skipped, the next complete one is used."""
    lookup = UsdaNutritionLookup(FakeUsda(foods=fixture("incomplete")), TtlCache(60, 10), 1.0)
    result = asyncio.run(lookup.lookup("mystery"))
    assert result.record is not None and result.record.food_db_ref == "fdc:2"


def test_cache_ttl_expiry(monkeypatch):
    """WP4-T03 / AC-4: an expired entry is fetched again."""
    now = [1000.0]
    monkeypatch.setattr("app.nutrition_lookup.service.time.monotonic", lambda: now[0])
    cache = TtlCache(ttl_seconds=30, max_entries=10)
    cache.set("k", "v")
    assert cache.get("k") == (True, "v")
    now[0] += 31
    assert cache.get("k") == (False, None)


def test_cache_evicts_oldest():
    """WP4-T03 / AC-4: bounded size, oldest insertion goes first."""
    cache = TtlCache(ttl_seconds=60, max_entries=2)
    cache.set("a", 1)
    cache.set("b", 2)
    cache.set("c", 3)
    assert cache.get("a") == (False, None)
    assert cache.get("b") == (True, 2)
    assert cache.get("c") == (True, 3)


# --- AC-5: outages -------------------------------------------------------------------------


def test_lookup_error_returns_unavailable_not_cached():
    """WP4-T04 / AC-5: UsdaError → unavailable, and the next call tries USDA again."""
    usda = FakeUsda(error=UsdaError("HTTP 503"))
    lookup = UsdaNutritionLookup(usda, TtlCache(60, 10), 1.0)

    assert asyncio.run(lookup.lookup("rice")) == LookupResult(None, "unavailable")
    usda.error = None
    assert asyncio.run(lookup.lookup("rice")).status == "found"
    assert usda.queries == ["rice", "rice"]


def test_lookup_timeout_unavailable():
    """WP4-T04 / AC-5: a USDA call slower than the lookup timeout degrades to unavailable."""
    usda = FakeUsda(delay=0.2)
    lookup = UsdaNutritionLookup(usda, TtlCache(60, 10), timeout_seconds=0.05)

    assert asyncio.run(lookup.lookup("rice")) == LookupResult(None, "unavailable")


# --- AC-8 (service half): search -----------------------------------------------------------


def test_search_returns_parseable_records_and_primes_cache():
    usda = FakeUsda()
    lookup = UsdaNutritionLookup(usda, TtlCache(60, 10), 1.0)

    results = asyncio.run(lookup.search("grilled chicken"))

    assert [r.food_db_ref for r in results] == ["fdc:2646170", "fdc:171077"]
    assert asyncio.run(lookup.lookup("grilled chicken")).record == results[0]
    assert usda.queries == ["grilled chicken"]


def test_search_raises_usda_error():
    lookup = UsdaNutritionLookup(FakeUsda(error=UsdaError("down")), TtlCache(60, 10), 1.0)
    with pytest.raises(UsdaError):
        asyncio.run(lookup.search("rice"))


def test_parse_food_accepts_spec_abridged_nutrient_shape():
    """WP4-T02 / AC-2: the published OpenAPI spec describes nutrients as
    {number, name, amount, unitName} (nutrient *numbers* 208/203/205/204) while the live API
    sends {nutrientId, nutrientName, value}; both are accepted."""
    raw = {
        "fdcId": 7,
        "description": "Spec-shaped food",
        "foodNutrients": [
            {"number": "208", "name": "Energy", "amount": 100, "unitName": "KCAL"},
            {"number": "203", "name": "Protein", "amount": 5, "unitName": "G"},
            {"number": "205", "name": "Carbohydrate, by difference", "amount": 10, "unitName": "G"},
            {"number": "204", "name": "Total lipid (fat)", "amount": 2, "unitName": "G"},
        ],
    }
    record = parse_food(raw)
    assert record is not None
    assert record.nutrition == Nutrition(calories=100, protein_g=5, carbs_g=10, fat_g=2)
    assert record.serving_g == 100


# --- AC-2 ranking: pick the plainest candidate, not just USDA's first -----------------------


def hit(fdc_id: int, description: str) -> dict:
    """A complete, parseable search hit with round per-100 g numbers."""
    return {
        "fdcId": fdc_id,
        "description": description,
        "foodNutrients": [
            {"nutrientId": 1008, "value": 100},
            {"nutrientId": 1003, "value": 5},
            {"nutrientId": 1005, "value": 10},
            {"nutrientId": 1004, "value": 2},
        ],
        "foodMeasures": [],
    }


def chosen(query: str, descriptions: list[str]) -> str:
    foods = [hit(i, d) for i, d in enumerate(descriptions)]
    lookup = UsdaNutritionLookup(FakeUsda(foods=foods), TtlCache(60, 10), 1.0)
    record = asyncio.run(lookup.lookup(query)).record
    assert record is not None
    return record.label


def test_ranking_prefers_the_food_over_a_dish_containing_it():
    """WP4-T08 / AC-2: USDA relevance puts compound dishes first – "white rice" returned
    "Beans and white rice" live on 2026-09-22. The item whose description *starts* with a
    searched word is the food the user photographed."""
    assert (
        chosen(
            "white rice",
            [
                "Beans and white rice",
                "Rice, white, cooked, glutinous",
                "Black beans and white rice",
            ],
        )
        == "Rice, white, cooked, glutinous"
    )
    assert chosen("broccoli", ["Fried broccoli", "Broccoli, raw", "Beef and broccoli"]) == (
        "Broccoli, raw"
    )


def test_ranking_requires_every_searched_word():
    """WP4-T08 / AC-2: a hit that misses a word of the label loses to one that has them all."""
    assert chosen("greek salad", ["Crab salad", "Greek Salad, no dressing"]) == (
        "Greek Salad, no dressing"
    )


def test_ranking_prefers_the_plainer_description():
    """WP4-T08 / AC-2: among equally good heads, fewer extra words wins."""
    assert chosen(
        "grilled chicken", ["Chicken wing, grilled with sauce", "Chicken fillet, grilled"]
    ) == ("Chicken fillet, grilled")


def test_ranking_matches_singular_and_plural():
    """WP4-T08 / AC-2: "scrambled eggs" must still find "Egg, whole, cooked, scrambled"."""
    assert chosen(
        "scrambled eggs", ["Fast foods, egg, scrambled", "Egg, whole, cooked, scrambled"]
    ) == ("Egg, whole, cooked, scrambled")


def test_ranking_keeps_usda_order_when_nothing_distinguishes():
    """WP4-T08 / AC-2: no signal → USDA's own relevance decides."""
    assert chosen("paneer", ["Palak Paneer", "Cheese, paneer"]) == "Palak Paneer"
