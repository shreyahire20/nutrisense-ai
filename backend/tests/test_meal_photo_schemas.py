"""WP4-T09 – verifies AC-6 of specs/NUTRI-12.md (FR-10) for meals read back later: a stored
item knows whether its nutrition traces to a food-database record, without the lookup being
repeated. History (WP6) and confirm (WP4) build the same shape."""

import uuid

from app.meal_photo.schemas import FoodItemOut
from app.models import FoodItem


def stored(**overrides) -> FoodItem:
    fields = {
        "id": uuid.uuid4(),
        "label": "grilled chicken",
        "confidence": 0.9,
        "portion": {"size": "medium", "multiplier": 1.0, "serving_g": 100, "grams": 100},
        "nutrition": {"calories": 151, "protein_g": 22.3, "carbs_g": 2.4, "fat_g": 5.8},
        "food_db_ref": "fdc:2706090",
    }
    return FoodItem(**{**fields, **overrides})


def test_from_stored_item_traces_to_a_record():
    """WP4-T09 / AC-6: a stored fdc reference means the values came from the database."""
    out = FoodItemOut.from_stored(stored())
    assert out.nutrition_status == "found"
    assert out.food_db_ref == "fdc:2706090"
    assert out.nutrition is not None


def test_from_stored_item_without_a_record():
    """WP4-T09 / AC-6: no reference, no values – the database had no such food. "unavailable"
    is a fact about the confirmation moment and is not reconstructed later."""
    out = FoodItemOut.from_stored(stored(food_db_ref=None, nutrition=None))
    assert out.nutrition_status == "not_found"
    assert out.nutrition is None


def test_from_stored_item_keeps_an_explicit_status():
    """WP4-T09 / AC-5: confirm knows the real outcome and passes it in."""
    out = FoodItemOut.from_stored(stored(food_db_ref=None, nutrition=None), "unavailable")
    assert out.nutrition_status == "unavailable"
