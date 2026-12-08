"""Plate-size portion heuristic (FR-07, CONTEXT.md §10): small / medium / large instead of
grams. `medium` is one standard serving; the multipliers are the WP3 assumption recorded in
specs/NUTRI-11.md open question 2. Nutrition values themselves come from the food database
(FR-10), never from here."""

import enum
from collections.abc import Iterable

from pydantic import BaseModel, Field


class PortionSize(enum.StrEnum):
    small = "small"
    medium = "medium"
    large = "large"


MULTIPLIERS: dict[PortionSize, float] = {
    PortionSize.small: 0.75,
    PortionSize.medium: 1.0,
    PortionSize.large: 1.5,
}


class Nutrition(BaseModel):
    """Calories and macros for one item or one meal (FR-10)."""

    model_config = {"frozen": True}

    calories: float = Field(ge=0)
    protein_g: float = Field(ge=0)
    carbs_g: float = Field(ge=0)
    fat_g: float = Field(ge=0)


def scale(base: Nutrition, size: PortionSize) -> Nutrition:
    """Scale one standard serving by the tapped portion size (UT-01).

    Raises ValueError for an unknown size or negative values.
    """
    try:
        factor = MULTIPLIERS[PortionSize(size)]
    except ValueError:
        raise ValueError(f"unknown portion size: {size!r}") from None
    values = base.model_dump()
    if any(v < 0 for v in values.values()):
        raise ValueError("nutrition values must be non-negative")
    return Nutrition(**{k: round(v * factor, 1) for k, v in values.items()})


def sum_nutrition(items: Iterable[Nutrition | None]) -> Nutrition | None:
    """Meal total over the items that have nutrition; None when no item has any."""
    present = [item for item in items if item is not None]
    if not present:
        return None
    return Nutrition(
        calories=round(sum(i.calories for i in present), 1),
        protein_g=round(sum(i.protein_g for i in present), 1),
        carbs_g=round(sum(i.carbs_g for i in present), 1),
        fat_g=round(sum(i.fat_g for i in present), 1),
    )
