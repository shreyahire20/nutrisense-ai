"""Fixed tap-only catalogues for the onboarding survey (FR-02, NFR-09).
Data, not schema: extend freely without a migration."""

from typing import NamedTuple


class Option(NamedTuple):
    value: str
    label: str


RESTRICTIONS: tuple[Option, ...] = (
    Option("vegetarian", "Vegetarian"),
    Option("vegan", "Vegan"),
    Option("pescatarian", "Pescatarian"),
    Option("gluten_free", "Gluten-free"),
    Option("lactose_free", "Lactose-free"),
    Option("nut_allergy", "Nut allergy"),
    Option("shellfish_allergy", "Shellfish allergy"),
    Option("halal", "Halal"),
    Option("kosher", "Kosher"),
    Option("low_sodium", "Low sodium"),
    Option("diabetic_friendly", "Diabetic-friendly"),
)

GOALS: tuple[Option, ...] = (
    Option("lose_weight", "Lose weight"),
    Option("maintain_weight", "Maintain weight"),
    Option("gain_muscle", "Gain muscle"),
    Option("eat_healthier", "Eat healthier"),
    Option("follow_diet_plan", "Follow my diet plan"),
    Option("more_protein", "More protein"),
    Option("less_sugar", "Less sugar"),
)

RESTRICTION_VALUES = frozenset(o.value for o in RESTRICTIONS)
GOAL_VALUES = frozenset(o.value for o in GOALS)
