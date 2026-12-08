"""The quick-tap question catalogue (FR-25, NFR-09; specs/NUTRI-14.md AC-4, AC-5).

Tap-only is a property of the type, not of a validator: a `Question` is a prompt plus a fixed
list of `Option`s and has nowhere to put typed input. Adding a free-text question would mean
changing this module, which UT-05 guards.

Questions are contextual: each belongs to one `Trigger` — the event that earns the right to ask
it. `GET /quick_tap/next` asks at most one per triggering event (FR-25).
"""

import enum
from dataclasses import dataclass


class Trigger(enum.StrEnum):
    """The moment that makes a question relevant."""

    meal_logged = "meal_logged"
    day_start = "day_start"


@dataclass(frozen=True, slots=True)
class Option:
    value: str
    label: str


@dataclass(frozen=True, slots=True)
class Question:
    id: str
    trigger: Trigger
    prompt: str
    options: tuple[Option, ...]


QUESTIONS: tuple[Question, ...] = (
    Question(
        id="hunger_after_meal",
        trigger=Trigger.meal_logged,
        prompt="How full do you feel now?",
        options=(
            Option("still_hungry", "Still hungry"),
            Option("just_right", "Just right"),
            Option("too_full", "Too full"),
        ),
    ),
    Question(
        id="mood_after_meal",
        trigger=Trigger.meal_logged,
        prompt="How do you feel about this meal?",
        options=(
            Option("happy", "Happy with it"),
            Option("neutral", "Neutral"),
            Option("regret", "Wish I'd eaten differently"),
        ),
    ),
    Question(
        id="plan_intent_today",
        trigger=Trigger.day_start,
        prompt="How closely do you want to follow your plan today?",
        options=(
            Option("strict", "Strictly"),
            Option("mostly", "Mostly"),
            Option("flexible", "Flexibly"),
        ),
    ),
)

_BY_ID = {question.id: question for question in QUESTIONS}


def questions_for(trigger: Trigger) -> tuple[Question, ...]:
    """Every question belonging to `trigger`, in catalogue order."""
    return tuple(question for question in QUESTIONS if question.trigger is trigger)


def question_by_id(question_id: str) -> Question:
    """The question with this id. Raises KeyError when it is not in the catalogue."""
    return _BY_ID[question_id]


def validate_option(question: Question, value: str) -> Option:
    """The option `value` names on `question` (AC-5).

    Raises ValueError for anything not on the tap list, which is how typed input — the thing
    NFR-09 forbids — is refused at the API boundary.
    """
    for option in question.options:
        if option.value == value:
            return option
    allowed = ", ".join(option.value for option in question.options)
    raise ValueError(f"{value!r} is not one of the options for {question.id} ({allowed})")
