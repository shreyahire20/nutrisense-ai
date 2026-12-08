"""IT-07 – verifies AC-4, AC-5, AC-6 of specs/NUTRI-14.md (FR-25, FR-26, NFR-09): one
contextual question per triggering event, tap-only answers, and each response linked to the
meal (or day) it belongs to."""

import uuid
from datetime import UTC, datetime

import pytest

from tests.checklist_fakes import ANA, BEN, make_meal, signup, user_id

LOGGED_AT = datetime(2026, 9, 22, 12, 30, tzinfo=UTC)


@pytest.fixture
def ana(client):
    return signup(client, ANA)


@pytest.fixture
def meal(client, db_session, ana):
    return make_meal(db_session, user_id(client, ana), LOGGED_AT, {"calories": 500})


def next_question(client, headers, meal_id):
    return client.get(
        "/api/v1/quick_tap/next",
        params={
            "trigger": "meal_logged",
            "linked_entity_type": "meal_log",
            "linked_entity_id": str(meal_id),
        },
        headers=headers,
    )


def answer(client, headers, question_id, value, meal_id):
    return client.post(
        "/api/v1/quick_tap/responses",
        json={
            "question_id": question_id,
            "option_value": value,
            "linked_entity_type": "meal_log",
            "linked_entity_id": str(meal_id),
        },
        headers=headers,
    )


def test_catalogue_lists_tap_only_questions(client, ana):
    """IT-07 / AC-5, NFR-09: the API exposes options to tap and no free-text field."""
    response = client.get("/api/v1/quick_tap/questions", headers=ana)
    assert response.status_code == 200, response.text
    questions = response.json()["questions"]
    assert questions
    for question in questions:
        assert question["prompt"]
        assert len(question["options"]) >= 2
        assert all(set(o) == {"value", "label"} for o in question["options"])


def test_one_question_is_offered_after_a_meal_is_logged(client, ana, meal):
    """IT-07 / AC-4, FR-25: at most one question per triggering event."""
    response = next_question(client, ana, meal.id)
    assert response.status_code == 200, response.text
    question = response.json()["question"]
    assert question is not None
    assert question["trigger"] == "meal_logged"
    assert question["options"]


def test_no_further_question_once_the_event_is_answered(client, ana, meal):
    """IT-07 / AC-4: the same meal must not be asked about twice."""
    question = next_question(client, ana, meal.id).json()["question"]
    created = answer(client, ana, question["id"], question["options"][0]["value"], meal.id)
    assert created.status_code == 201, created.text
    assert next_question(client, ana, meal.id).json()["question"] is None


def test_a_different_meal_gets_its_own_question(client, ana, db_session, meal):
    """Each triggering event is independent — answering for one meal does not silence the next."""
    question = next_question(client, ana, meal.id).json()["question"]
    answer(client, ana, question["id"], question["options"][0]["value"], meal.id)
    second = make_meal(db_session, user_id(client, ana), LOGGED_AT, {"calories": 400})
    assert next_question(client, ana, second.id).json()["question"] is not None


def test_a_stored_response_references_its_meal(client, ana, meal):
    """IT-07 / AC-6, FR-26: the response carries the originating meal id and question id."""
    question = next_question(client, ana, meal.id).json()["question"]
    value = question["options"][1]["value"]
    created = answer(client, ana, question["id"], value, meal.id)
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["question_id"] == question["id"]
    assert body["linked_entity_type"] == "meal_log"
    assert body["linked_entity_id"] == str(meal.id)
    assert body["response"]["value"] == value
    assert body["created_at"]


def test_responses_can_be_read_back_for_an_entity(client, ana, meal):
    """IT-07 / AC-6: the answers for a meal are retrievable by its id."""
    question = next_question(client, ana, meal.id).json()["question"]
    answer(client, ana, question["id"], question["options"][0]["value"], meal.id)
    response = client.get(
        "/api/v1/quick_tap/responses",
        params={"linked_entity_id": str(meal.id)},
        headers=ana,
    )
    assert response.status_code == 200, response.text
    stored = response.json()["responses"]
    assert [r["question_id"] for r in stored] == [question["id"]]


def test_an_option_outside_the_tap_list_is_rejected(client, ana, meal):
    """IT-07 / AC-5, NFR-09: typed input cannot sneak in through the option field."""
    question = next_question(client, ana, meal.id).json()["question"]
    response = answer(client, ana, question["id"], "I typed this myself", meal.id)
    assert response.status_code == 422, response.text
    assert "option" in response.text.lower()


def test_an_unknown_question_is_rejected(client, ana, meal):
    response = answer(client, ana, "no-such-question", "still_hungry", meal.id)
    assert response.status_code == 404, response.text


def test_answering_for_someone_elses_meal_is_rejected(client, ana, db_session, meal):
    """SC-01: another user's meal is neither askable nor answerable."""
    ben = signup(client, BEN)
    assert next_question(client, ben, meal.id).status_code == 404
    response = answer(client, ben, "hunger_after_meal", "just_right", meal.id)
    assert response.status_code == 404, response.text


def test_answering_for_an_unknown_meal_is_rejected(client, ana):
    response = answer(client, ana, "hunger_after_meal", "just_right", uuid.uuid4())
    assert response.status_code == 404, response.text


def test_responses_are_private_to_their_owner(client, ana, db_session, meal):
    """IT-07 / AC-6, SC-01: Ben cannot read the answers Ana gave about her meal."""
    question = next_question(client, ana, meal.id).json()["question"]
    answer(client, ana, question["id"], question["options"][0]["value"], meal.id)
    ben = signup(client, BEN)
    response = client.get(
        "/api/v1/quick_tap/responses",
        params={"linked_entity_id": str(meal.id)},
        headers=ben,
    )
    assert response.json()["responses"] == []
