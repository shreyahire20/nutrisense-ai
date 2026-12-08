"""UT-01 – verifies AC-4 of specs/NUTRI-11.md (FR-07, FR-10): portion-to-nutrition scaling
with small/medium/large multipliers, incl. zero/invalid boundaries."""

import pytest

from app.meal_photo.portion import MULTIPLIERS, Nutrition, PortionSize, scale, sum_nutrition

BASE = Nutrition(calories=200, protein_g=10, carbs_g=30, fat_g=5)


@pytest.mark.parametrize(
    ("size", "factor"),
    [("small", 0.75), ("medium", 1.0), ("large", 1.5)],
)
def test_scale_small_medium_large(size, factor):
    """UT-01 / AC-4, FR-07: every macro is multiplied by the size's multiplier."""
    result = scale(BASE, PortionSize(size))
    assert result == Nutrition(
        calories=round(200 * factor, 1),
        protein_g=round(10 * factor, 1),
        carbs_g=round(30 * factor, 1),
        fat_g=round(5 * factor, 1),
    )
    assert MULTIPLIERS[PortionSize(size)] == factor


def test_scale_zero_base():
    """UT-01 / AC-4: a zero base maps to zero for every size."""
    zero = Nutrition(calories=0, protein_g=0, carbs_g=0, fat_g=0)
    assert scale(zero, PortionSize.large) == zero


def test_scale_rejects_invalid_size():
    """UT-01 / AC-4: an unknown size is rejected, not silently treated as medium."""
    with pytest.raises(ValueError):
        scale(BASE, "huge")  # type: ignore[arg-type]


def test_scale_rejects_negative():
    """UT-01 / AC-4: negative nutrition values are invalid input."""
    with pytest.raises(ValueError):
        scale(Nutrition(calories=-1, protein_g=0, carbs_g=0, fat_g=0), PortionSize.medium)


def test_sum_nutrition():
    """UT-01 / AC-6: totals are the sum of the items that have nutrition; none → None."""
    assert sum_nutrition([]) is None
    assert sum_nutrition([None, None]) is None
    total = sum_nutrition([BASE, None, scale(BASE, PortionSize.small)])
    assert total == Nutrition(calories=350, protein_g=17.5, carbs_g=52.5, fat_g=8.8)
