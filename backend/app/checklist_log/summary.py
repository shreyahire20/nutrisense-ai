"""Daily and weekly nutrition totals for the dashboard (FR-28; specs/NUTRI-14.md AC-8).

The dashboard only ever adds up what is already stored on confirmed meals — it never recomputes
or estimates nutrition, so the totals trace back to food-database records exactly as FR-10
requires. Meals whose items had no database match contribute nothing but are still counted, so
the meal count and the calorie total can legitimately disagree.
"""

from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

from app.meal_photo.portion import Nutrition

Period = Literal["day", "week"]

ZERO = Nutrition(calories=0, protein_g=0, carbs_g=0, fat_g=0)


@dataclass(frozen=True, slots=True)
class DayTotals:
    date: date
    totals: Nutrition
    meal_count: int


@dataclass(frozen=True, slots=True)
class Summary:
    period: Period
    start: date
    end: date
    totals: Nutrition
    meal_count: int
    days: list[DayTotals]


def period_range(period: Period, day: date) -> tuple[date, date]:
    """Inclusive first and last day of the period containing `day`.

    A week is the Monday–Sunday ISO week (specs/NUTRI-14.md open question 2).
    """
    if period == "day":
        return day, day
    if period == "week":
        monday = day - timedelta(days=day.weekday())
        return monday, monday + timedelta(days=6)
    raise ValueError(f"unknown period: {period!r}")


def _add(left: Nutrition, right: Nutrition) -> Nutrition:
    return Nutrition(
        calories=round(left.calories + right.calories, 1),
        protein_g=round(left.protein_g + right.protein_g, 1),
        carbs_g=round(left.carbs_g + right.carbs_g, 1),
        fat_g=round(left.fat_g + right.fat_g, 1),
    )


def summarize(period: Period, day: date, meals: list[tuple[date, Nutrition | None]]) -> Summary:
    """Totals for the period containing `day`, plus one breakdown entry per day in it.

    `meals` is (day the meal was logged, its stored total). Entries outside the period are
    ignored rather than trusted, so a caller's date filter can never skew the dashboard.
    """
    start, end = period_range(period, day)
    per_day: dict[date, tuple[Nutrition, int]] = {}
    current = start
    while current <= end:
        per_day[current] = (ZERO, 0)
        current += timedelta(days=1)

    for logged_on, nutrition in meals:
        if logged_on not in per_day:
            continue
        totals, count = per_day[logged_on]
        per_day[logged_on] = (_add(totals, nutrition) if nutrition else totals, count + 1)

    days = [DayTotals(d, totals, count) for d, (totals, count) in sorted(per_day.items())]
    overall = ZERO
    for entry in days:
        overall = _add(overall, entry.totals)
    return Summary(
        period=period,
        start=start,
        end=end,
        totals=overall,
        meal_count=sum(entry.meal_count for entry in days),
        days=days,
    )
