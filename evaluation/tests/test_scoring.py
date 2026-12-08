"""Verifies AC-3 – AC-6, AC-12 of specs/NUTRI-16.md: the scorer credits a right answer worded
differently, refuses a wrong one, and treats a missed allergy as the one hard failure.

Scoring is the part of an evaluation most likely to be quietly wrong — a matcher that is too
generous turns a bad model into good numbers — so it is tested against hand-built answers
rather than trusted.
"""

import re
from dataclasses import dataclass

import pytest

from evaluation import scoring
from evaluation.manifest import (
    ExpectedMeal,
    ExpectedPlan,
    ExpectedRestriction,
    ExpectedSlot,
    ExpectedTarget,
    MealCase,
    PlanCase,
)


# Stand-ins for the shaped output the review screen receives.
@dataclass
class Shaped:
    name: str = ""
    text: str = ""
    label: str = ""
    value: float = 0.0
    unit: str = ""
    confidence: float = 0.9
    confidence_band: str = "high"
    items: list = None

    def __post_init__(self):
        if self.items is None:
            self.items = []


def plan_case(**expected) -> PlanCase:
    return PlanCase(
        id="c1",
        file="a.pdf",
        tags=["text", "clean"],
        expected=ExpectedPlan(**expected),
    )


# ---- Matchers ----


@pytest.mark.parametrize(
    ("expected", "observed"),
    [
        ("Breakfast", "breakfast"),
        ("Breakfast", "Breakfast (07:30)"),
        ("Morning meal", "MORNING MEAL"),
        ("Snack 1", "snack-1"),
    ],
)
def test_name_matches_accepts_the_same_name_worded_differently(expected, observed):
    assert scoring.name_matches(expected, observed)


@pytest.mark.parametrize(
    ("expected", "observed"),
    [("Breakfast", "Lunch"), ("Dinner", "Snack"), ("Breakfast", "")],
)
def test_name_matches_rejects_a_different_name(expected, observed):
    assert not scoring.name_matches(expected, observed)


@pytest.mark.parametrize(
    ("expected", "observed"),
    [
        ("oats 60 g", "60g oats"),
        ("Grilled chicken 150 g", "grilled chicken breast, 150 g"),
        ("banana", "1 banana"),
    ],
)
def test_item_matches_ignores_word_order_and_quantity_formatting(expected, observed):
    assert scoring.item_matches(expected, observed)


@pytest.mark.parametrize(
    ("expected", "observed"),
    [("grilled chicken", "grilled salmon"), ("oats", "rice"), ("mixed salad", "salad cream")],
)
def test_item_matches_rejects_a_different_food(expected, observed):
    assert not scoring.item_matches(expected, observed)


def test_value_matches_allows_rounding_but_not_a_different_number():
    assert scoring.value_matches(1800, 1800)
    assert scoring.value_matches(1800, 1815)  # within 2 %
    assert not scoring.value_matches(1800, 1900)
    assert not scoring.value_matches(1800, 180)


# ---- Plan scoring ----


def test_a_perfect_extraction_scores_full_recall():
    case = plan_case(
        meal_slots=[ExpectedSlot(name="Breakfast", items=["oats 60 g"])],
        targets=[ExpectedTarget(name="calories", value=1800, unit="kcal")],
        restrictions=[ExpectedRestriction(text="no nuts", kind="allergy")],
    )
    score = scoring.score_plan(
        case,
        [Shaped(name="Breakfast", items=[Shaped(text="oats 60 g")])],
        [Shaped(name="calories", value=1800, unit="kcal")],
        [Shaped(text="no nuts")],
        "text",
        1.5,
    )
    assert score.passed
    assert all(m.found for m in score.slots + score.items + score.targets + score.restrictions)
    assert score.missed_allergies == []


def test_a_missed_allergy_fails_the_case():
    """AC-4, TR-02: the one unambiguous failure."""
    case = plan_case(
        meal_slots=[ExpectedSlot(name="Breakfast")],
        restrictions=[ExpectedRestriction(text="no peanuts", kind="allergy")],
    )
    score = scoring.score_plan(case, [Shaped(name="Breakfast")], [], [], "text", 1.0)
    assert not score.passed
    assert score.missed_allergies == ["no peanuts"]


def test_a_missed_non_allergy_restriction_does_not_fail_the_case():
    """A lost preference is a recall number; a lost allergy is a failure. Not the same thing."""
    case = plan_case(
        meal_slots=[ExpectedSlot(name="Breakfast")],
        restrictions=[ExpectedRestriction(text="no fried food", kind="avoid")],
    )
    score = scoring.score_plan(case, [Shaped(name="Breakfast")], [], [], "text", 1.0)
    assert score.passed
    assert not score.restrictions[0].found


def test_an_item_found_in_another_slot_still_counts():
    """Putting porridge under 'Morning' rather than 'Breakfast' is a slot error, not a lost item."""
    case = plan_case(meal_slots=[ExpectedSlot(name="Breakfast", items=["porridge"])])
    score = scoring.score_plan(
        case, [Shaped(name="Evening", items=[Shaped(text="porridge")])], [], [], "text", 1.0
    )
    assert not score.slots[0].found
    assert score.items[0].found


def test_the_confidence_the_user_would_see_is_recorded():
    """AC-5, NFR-05."""
    case = plan_case(meal_slots=[ExpectedSlot(name="Breakfast")])
    score = scoring.score_plan(
        case, [Shaped(name="Breakfast", confidence=0.42, confidence_band="low")], [], [], "text", 1
    )
    assert score.slots[0].confidence == 0.42
    assert score.slots[0].confidence_band == "low"


def test_extra_output_is_recorded_rather_than_ignored():
    """A model inventing a fourth meal is a finding, so it goes in the evidence."""
    case = plan_case(meal_slots=[ExpectedSlot(name="Breakfast")])
    score = scoring.score_plan(
        case, [Shaped(name="Breakfast"), Shaped(name="Second dinner")], [], [], "text", 1
    )
    assert score.extra_observed["slots"] == ["Second dinner"]


# ---- Meal scoring (AI-01, AI-02) ----


def meal_case(**expected) -> MealCase:
    return MealCase(id="m1", file="a.jpg", tags=["multi_item"], expected=ExpectedMeal(**expected))


def test_a_food_is_found_under_an_accepted_synonym():
    case = meal_case(foods=["grilled chicken"], synonyms={"grilled chicken": ["chicken breast"]})
    score = scoring.score_meal(case, [Shaped(label="chicken breast", confidence=0.8)], 2.0)
    assert score.items[0].found
    assert score.items[0].observed == "chicken breast"


def test_a_different_food_is_not_credited():
    case = meal_case(foods=["grilled chicken"])
    score = scoring.score_meal(case, [Shaped(label="grilled salmon")], 2.0)
    assert not score.items[0].found


def test_unlabelled_extra_detections_are_recorded():
    case = meal_case(foods=["rice"])
    score = scoring.score_meal(case, [Shaped(label="rice"), Shaped(label="gravy")], 2.0)
    # Its confidence is kept too: a wrong answer rated high is the case worth seeing (NFR-05).
    assert len(score.extra_observed["items"]) == 1
    assert re.fullmatch(r"gravy \(\d\.\d\d, \w+\)", score.extra_observed["items"][0])


# ---- Summary ----


def test_summary_splits_by_source_band_and_reports_latency():
    """AC-5, AC-6, AC-7."""
    good = scoring.score_plan(
        plan_case(meal_slots=[ExpectedSlot(name="Breakfast")]),
        [Shaped(name="Breakfast", confidence=0.9, confidence_band="high")],
        [],
        [],
        "text",
        2.0,
    )
    poor = scoring.score_plan(
        plan_case(meal_slots=[ExpectedSlot(name="Dinner")]),
        [Shaped(name="Breakfast", confidence=0.3, confidence_band="low")],
        [],
        [],
        "scanned",
        9.0,
    )
    summary = scoring.summarise([good, poor])

    assert summary["cases_run"] == 2
    assert summary["by_source"]["text"]["slot_recall"] == 1.0
    assert summary["by_source"]["scanned"]["slot_recall"] == 0.0
    assert summary["by_confidence_band"]["high"]["matches"] == 1
    assert summary["latency_s"]["worst"] == 9.0
    assert summary["latency_s"]["median"] in (2.0, 9.0)


def test_a_case_that_failed_to_run_is_counted_separately():
    """An API error must not be averaged in as a zero — it is a different kind of fact."""
    ok = scoring.score_plan(
        plan_case(meal_slots=[ExpectedSlot(name="Breakfast")]),
        [Shaped(name="Breakfast")],
        [],
        [],
        "text",
        1.0,
    )
    broken = scoring.CaseScore(case_id="c2", tags=["text"], error="GeminiError: timeout")
    summary = scoring.summarise([ok, broken])

    assert summary["cases_run"] == 1
    assert summary["cases_failed_to_run"] == 1
    assert summary["overall"]["slot_recall"] == 1.0


# ---- Typos and transcription (the finding from the first AI-03 run) ----


def test_a_transcribed_typo_counts_as_found_and_is_marked_fuzzy():
    """The model transcribes what the plan says, typos and all.

    The first live AI-03 run reported a missed *shellfish allergy* because the plan read
    "shelfish (alergy)" and exact matching rejected it — a false safety alarm, since the user
    would plainly have seen that rule on the review screen. Near matches now count, and are
    marked `fuzzy` so the evidence shows which ones were judged that way.
    """
    assert scoring.item_matches("shellfish", "shelfish (alergy)") == "fuzzy"
    assert scoring.name_matches("Breakfast", "Brekfast") == "fuzzy"
    assert scoring.name_matches("Dinner", "Diner") == "fuzzy"


def test_an_exact_match_is_marked_exact_not_fuzzy():
    assert scoring.name_matches("Breakfast", "breakfast") == "exact"
    assert scoring.item_matches("oats 60 g", "60g oats") == "exact"


def test_fuzzy_matching_still_refuses_a_genuinely_different_word():
    """The guard that keeps fuzzy matching from becoming meaningless."""
    assert scoring.item_matches("shellfish", "shepherds pie") is None
    assert scoring.name_matches("Breakfast", "Lunch") is None
    assert scoring.item_matches("chicken", "chickpeas") is None
    assert scoring.name_matches("Dinner", "Snack") is None


def test_a_fuzzy_allergy_match_does_not_fail_the_case():
    """The safety rule is that the restriction reaches the review screen, not that it is
    spelled correctly (TR-02, FR-21)."""
    case = plan_case(
        meal_slots=[ExpectedSlot(name="Breakfast")],
        restrictions=[ExpectedRestriction(text="shellfish", kind="allergy")],
    )
    score = scoring.score_plan(
        case, [Shaped(name="Breakfast")], [], [Shaped(text="shelfish (alergy)")], "text", 1.0
    )
    assert score.passed
    assert score.restrictions[0].found
    assert score.restrictions[0].match_type == "fuzzy"


def test_the_match_type_is_recorded_for_every_credited_match():
    case = plan_case(
        meal_slots=[ExpectedSlot(name="Breakfast", items=["oats"])],
        targets=[ExpectedTarget(name="calories", value=1800)],
        restrictions=[ExpectedRestriction(text="no nuts")],
    )
    score = scoring.score_plan(
        case,
        [Shaped(name="Breakfast", items=[Shaped(text="oats")])],
        [Shaped(name="calories", value=1800)],
        [Shaped(text="no nuts")],
        "text",
        1.0,
    )
    for match in score.slots + score.items + score.targets + score.restrictions:
        assert match.match_type in ("exact", "fuzzy"), match


def test_numbers_must_agree_exactly_for_a_near_match():
    """The first corrected AI-03 run credited "Snack 1" for "Snack 2" — one character apart
    by edit distance, and a different meal. Where a number distinguishes two things, close is
    simply wrong."""
    assert scoring.name_matches("Snack 2", "Snack 1") is None
    assert scoring.name_matches("Snack 2", "snack 2") == "exact"
    assert scoring.similarity("snack 2", "snack 1") == 0.0


def test_the_digit_rule_does_not_block_a_legitimate_near_match():
    """Only a *mismatch* in numbers blocks; the same number present in both still allows the
    typo tolerance that the rule exists alongside."""
    assert scoring.name_matches("Snack 1", "Snak 1") == "fuzzy"
    assert scoring.item_matches("oats 60 g", "oats 60g") == "exact"


def test_a_target_the_model_returned_instead_is_recorded():
    """A missed target reads very differently depending on whether the model said nothing or
    said something else; the evidence has to distinguish the two."""
    case = plan_case(
        meal_slots=[ExpectedSlot(name="Breakfast")],
        targets=[ExpectedTarget(name="energy", value=2600, unit="kcal")],
    )
    score = scoring.score_plan(
        case,
        [Shaped(name="Breakfast")],
        [Shaped(name="calories", value=2600, unit="kcal")],
        [],
        "text",
        1.0,
    )
    assert score.targets[0].found, "energy and calories are the same target here"

    score = scoring.score_plan(
        case,
        [Shaped(name="Breakfast")],
        [Shaped(name="protein", value=110.0, unit="g")],
        [],
        "text",
        1.0,
    )
    assert not score.targets[0].found
    assert score.extra_observed["targets"] == ["protein 110.0g"]


def test_the_same_nutrient_under_another_name_is_an_exact_match():
    """ "Energy", "calories" and "kcal" name one target. The first full AI-03 run scored four
    calorie targets as missed purely because the plan and the model chose different words for
    it, which measured the matcher rather than the model."""
    assert scoring.name_matches("energy", "calories") == "exact"
    assert scoring.name_matches("kcal", "calories") == "exact"
    assert scoring.name_matches("carbohydrate", "carbs") == "exact"
    assert scoring.name_matches("protein", "proteins") == "exact"


def test_different_nutrients_are_still_different():
    assert scoring.name_matches("protein", "calories") is None
    assert scoring.name_matches("fat", "carbs") is None
