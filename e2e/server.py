"""The API under test for ST-01 and ST-02 (specs/NUTRI-15.md AC-8, AC-9).

A real uvicorn process serving the real app against a real database. Only the two external
systems are stubbed, and they are stubbed from out here through `dependency_overrides` rather
than by putting a test mode inside the application — the code under test is the shipped code.

Run:  E2E_DATABASE_URL=... python e2e/server.py
"""

import os
import sys
from pathlib import Path

BACKEND = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(BACKEND))

import uvicorn  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from sqlalchemy import create_engine, text  # noqa: E402

from app.integrations.gemini import (  # noqa: E402
    DetectedFood,
    DietPlanExtraction,
    ExtractedItem,
    ExtractedRestriction,
    ExtractedSlot,
    ExtractedTarget,
)
from app.main import create_app  # noqa: E402
from app.meal_photo.dependencies import get_gemini_client, get_nutrition_lookup  # noqa: E402
from app.meal_photo.portion import Nutrition  # noqa: E402
from app.nutrition_lookup.service import FoodRecord, LookupResult  # noqa: E402


class StubGemini:
    """Deterministic stand-in for the vision and document model.

    The meal returns one high-confidence item and one low-confidence item, so ST-01 has
    something to correct; the plan returns two slots and a restriction for ST-02 to edit.
    """

    async def identify_food(self, image: bytes, mime_type: str):
        return [
            DetectedFood(
                label="grilled chicken",
                confidence=0.93,
                portion_size="medium",
                alternatives=["roast turkey"],
            ),
            DetectedFood(
                label="white rice",
                confidence=0.41,
                portion_size="small",
                alternatives=["quinoa", "couscous"],
            ),
        ]

    async def extract_diet_plan(self, document: bytes, mime_type: str):
        return DietPlanExtraction(
            meal_slots=[
                ExtractedSlot(
                    name="Breakfast",
                    time_hint="7:30",
                    items=[ExtractedItem(text="oats 60 g", confidence=0.9)],
                    confidence=0.9,
                ),
                ExtractedSlot(
                    name="Lunch",
                    time_hint="13:00",
                    items=[ExtractedItem(text="grilled chicken 150 g", confidence=0.88)],
                    confidence=0.88,
                ),
            ],
            targets=[ExtractedTarget(name="calories", value=1800, unit="kcal", confidence=0.85)],
            restrictions=[
                ExtractedRestriction(text="no peanuts", kind="allergy", confidence=0.95)
            ],
        )


class StubLookup:
    """Stands in for USDA FoodData Central with two known foods.

    Implements the `NutritionLookup` Protocol as WP4 (NUTRI-12) defines it: `lookup` returns a
    `LookupResult` carrying a status, so "the database is down" and "no such food" stay
    distinguishable (NFR-10).
    """

    RECORDS = {
        "grilled chicken": FoodRecord(
            food_db_ref="fdc:171077",
            label="Chicken, broilers or fryers, breast, grilled",
            serving_g=100,
            serving_label="100 g",
            nutrition=Nutrition(calories=165, protein_g=31, carbs_g=0, fat_g=3.6),
        ),
        "quinoa": FoodRecord(
            food_db_ref="fdc:168917",
            label="Quinoa, cooked",
            serving_g=100,
            serving_label="100 g",
            nutrition=Nutrition(calories=120, protein_g=4.4, carbs_g=21.3, fat_g=1.9),
        ),
    }

    async def lookup(self, label: str) -> LookupResult:
        record = self.RECORDS.get(label.lower())
        return LookupResult(record, "found") if record else LookupResult(None, "not_found")

    async def search(self, label: str) -> list[FoodRecord]:
        needle = label.lower()
        return [record for key, record in self.RECORDS.items() if needle in key]


def reset_database(url: str) -> None:
    """A clean, migrated database per run, so the journeys start from a known state."""
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text("DROP SCHEMA IF EXISTS public CASCADE"))
        conn.execute(text("CREATE SCHEMA public"))
    engine.dispose()
    cfg = Config(str(BACKEND / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND / "alembic"))
    cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(cfg, "head")


def build_app():
    app = create_app()
    app.dependency_overrides[get_gemini_client] = lambda: StubGemini()
    app.dependency_overrides[get_nutrition_lookup] = lambda: StubLookup()
    return app


if __name__ == "__main__":
    reset_database(os.environ["DATABASE_URL"])
    uvicorn.run(build_app(), host="127.0.0.1", port=int(os.environ.get("E2E_API_PORT", "8011")))
