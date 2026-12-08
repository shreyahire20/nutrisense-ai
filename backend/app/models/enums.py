import enum


class MealSource(enum.StrEnum):
    photo = "photo"
    manual = "manual"


class MealStatus(enum.StrEnum):
    """Confirmation-before-commit (FR-08, NFR-04): only `confirmed` meals count as logged."""

    pending = "pending"
    confirmed = "confirmed"


class LinkedEntityType(enum.StrEnum):
    """What a quick-tap response refers to (FR-26)."""

    meal_log = "meal_log"
    diet_plan = "diet_plan"
    day = "day"
