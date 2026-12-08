"""UT-05 – verifies AC-4, AC-5 of specs/NUTRI-14.md (FR-25, NFR-09): the quick-tap question
catalogue is tap-only by construction and every trigger offers at least one question."""

import pytest

from app.quick_tap import catalogue


def test_every_question_offers_tap_options_only():
    """UT-05 / AC-5, NFR-09: a question is a prompt plus a fixed option list. There is no
    free-text variant, so no question can ever require typing."""
    assert catalogue.QUESTIONS, "the catalogue must not be empty"
    for question in catalogue.QUESTIONS:
        assert question.options, f"{question.id} has no options to tap"
        assert len(question.options) >= 2, f"{question.id} needs a real choice"
        values = [option.value for option in question.options]
        assert len(values) == len(set(values)), f"{question.id} has duplicate option values"
        assert all(option.label.strip() for option in question.options)
        assert not hasattr(question, "free_text")


def test_question_ids_are_unique():
    ids = [question.id for question in catalogue.QUESTIONS]
    assert len(ids) == len(set(ids))


def test_questions_for_trigger_filters_by_trigger():
    """UT-05 / AC-4: the meal-logged trigger has questions and they all carry that trigger."""
    questions = catalogue.questions_for(catalogue.Trigger.meal_logged)
    assert questions
    assert all(q.trigger is catalogue.Trigger.meal_logged for q in questions)


def test_every_trigger_has_at_least_one_question():
    for trigger in catalogue.Trigger:
        assert catalogue.questions_for(trigger), f"no question for trigger {trigger}"


def test_question_by_id_returns_the_question():
    question = catalogue.QUESTIONS[0]
    assert catalogue.question_by_id(question.id) is question


def test_question_by_id_rejects_an_unknown_id():
    with pytest.raises(KeyError):
        catalogue.question_by_id("no-such-question")


def test_validate_option_accepts_a_listed_value():
    question = catalogue.QUESTIONS[0]
    option = question.options[0]
    assert catalogue.validate_option(question, option.value) is option


def test_validate_option_rejects_an_unlisted_value():
    """UT-05 / AC-5: anything outside the tap list — including free text — is refused."""
    question = catalogue.QUESTIONS[0]
    with pytest.raises(ValueError, match="not one of the options"):
        catalogue.validate_option(question, "I typed this myself")
