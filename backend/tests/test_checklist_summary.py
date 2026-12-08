"""UT-06 – verifies AC-8 of specs/NUTRI-14.md (FR-28): the dashboard's daily and weekly totals
are the plain sum of that period's confirmed meals, and an empty period reports zero, not a
missing value."""

from datetime import date

import pytest

from app.checklist_log import summary
from app.meal_photo.portion import Nutrition

MONDAY = date(2026, 9, 21)
WEDNESDAY = date(2026, 9, 23)
SUNDAY = date(2026, 9, 27)

BREAKFAST = Nutrition(calories=320.0, protein_g=12.5, carbs_g=48.0, fat_g=7.5)
LUNCH = Nutrition(calories=610.0, protein_g=41.0, carbs_g=55.5, fat_g=22.0)


def test_day_range_is_the_single_day():
    assert summary.period_range("day", WEDNESDAY) == (WEDNESDAY, WEDNESDAY)


def test_week_range_is_the_iso_week_containing_the_date():
    """AC-8 / open question 2: Monday–Sunday ISO week."""
    assert summary.period_range("week", WEDNESDAY) == (MONDAY, SUNDAY)


@pytest.mark.parametrize("day", [MONDAY, WEDNESDAY, SUNDAY])
def test_week_range_is_stable_across_the_whole_week(day):
    assert summary.period_range("week", day) == (MONDAY, SUNDAY)


def test_week_range_rejects_an_unknown_period():
    with pytest.raises(ValueError, match="unknown period"):
        summary.period_range("fortnight", WEDNESDAY)


def test_totals_sum_every_meal_in_the_period():
    """UT-06 / AC-8: totals equal the sum of the period's logged meals."""
    result = summary.summarize(
        "week", WEDNESDAY, [(MONDAY, BREAKFAST), (MONDAY, LUNCH), (WEDNESDAY, BREAKFAST)]
    )
    assert result.meal_count == 3
    assert result.totals == Nutrition(calories=1250.0, protein_g=66.0, carbs_g=151.5, fat_g=37.0)


def test_totals_of_an_empty_period_are_zero():
    """AC-8: a day with no meals shows 0 kcal rather than a blank dashboard."""
    result = summary.summarize("day", WEDNESDAY, [])
    assert result.meal_count == 0
    assert result.totals == Nutrition(calories=0, protein_g=0, carbs_g=0, fat_g=0)


def test_meals_without_nutrition_are_counted_but_add_nothing():
    """A meal whose items had no food-database match (FR-10) must not invent numbers."""
    result = summary.summarize("day", WEDNESDAY, [(WEDNESDAY, BREAKFAST), (WEDNESDAY, None)])
    assert result.meal_count == 2
    assert result.totals == BREAKFAST


def test_week_breakdown_has_one_entry_per_day_of_the_week():
    """AC-8: the week view carries a per-day breakdown, including the days with no meals."""
    result = summary.summarize("week", WEDNESDAY, [(MONDAY, LUNCH), (WEDNESDAY, BREAKFAST)])
    assert [d.date for d in result.days] == [date(2026, 9, day) for day in range(21, 28)]
    by_date = {d.date: d for d in result.days}
    assert by_date[MONDAY].totals == LUNCH
    assert by_date[MONDAY].meal_count == 1
    assert by_date[date(2026, 9, 22)].meal_count == 0
    assert by_date[date(2026, 9, 22)].totals.calories == 0


def test_day_breakdown_is_the_single_day():
    result = summary.summarize("day", WEDNESDAY, [(WEDNESDAY, LUNCH)])
    assert [d.date for d in result.days] == [WEDNESDAY]


def test_meals_outside_the_period_are_ignored():
    """Guards the caller: a stray row from another week must not reach the totals."""
    result = summary.summarize("day", WEDNESDAY, [(WEDNESDAY, LUNCH), (MONDAY, BREAKFAST)])
    assert result.meal_count == 1
    assert result.totals == LUNCH
