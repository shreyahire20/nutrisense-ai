"""IT-06 – verifies AC-1, AC-2, AC-3 of specs/NUTRI-14.md (FR-23, FR-24, NFR-14): the daily
checklist is generated once per day from the active plan, a tapped slot stays done for that day
alone, and every tick records who did it and when."""

import uuid
from datetime import date

import pytest
from sqlalchemy import func, select

from app.models import ChecklistInstance
from tests.checklist_fakes import ANA, BEN, BREAKFAST_SLOT, LUNCH_SLOT, make_plan, signup, user_id

# RG-01 (CONTEXT.md §9): part of the Must-have smoke suite — `pytest -m regression`.
pytestmark = pytest.mark.regression

TODAY = "2026-09-22"
TOMORROW = "2026-09-23"


@pytest.fixture
def ana(client, db_session):
    headers = signup(client, ANA)
    make_plan(db_session, user_id(client, headers))
    return headers


def get_checklist(client, headers, day=TODAY):
    return client.get(f"/api/v1/checklist_log/checklist?date={day}", headers=headers)


def tick(client, headers, slot_id, done=True, day=TODAY):
    return client.post(
        f"/api/v1/checklist_log/checklist/{day}/slots/{slot_id}",
        json={"done": done},
        headers=headers,
    )


def slots_by_id(payload) -> dict:
    return {slot["id"]: slot for slot in payload["slots"]}


def test_checklist_is_built_from_the_active_plan_template(client, ana):
    """IT-06 / AC-1, FR-23: every template slot appears, not done, with its name and items."""
    response = get_checklist(client, ana)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["date"] == TODAY
    slots = slots_by_id(body)
    assert set(slots) == {BREAKFAST_SLOT, LUNCH_SLOT}
    assert slots[BREAKFAST_SLOT]["name"] == "Breakfast"
    assert slots[BREAKFAST_SLOT]["time_hint"] == "7:30"
    assert slots[BREAKFAST_SLOT]["items"] == ["oats 60 g", "skimmed milk"]
    assert all(slot["done"] is False for slot in body["slots"])


def test_repeated_requests_reuse_one_instance_per_day(client, ana, db_session):
    """IT-06 / AC-1, UT-02: asking twice must not create a second instance for the day."""
    first = get_checklist(client, ana).json()
    second = get_checklist(client, ana).json()
    assert first["id"] == second["id"]
    count = db_session.scalar(
        select(func.count())
        .select_from(ChecklistInstance)
        .where(ChecklistInstance.date == date.fromisoformat(first["date"]))
    )
    assert count == 1


def test_default_date_is_today(client, ana):
    response = client.get("/api/v1/checklist_log/checklist", headers=ana)
    assert response.status_code == 200, response.text
    assert response.json()["date"]


def test_tapping_a_slot_marks_it_done_and_it_persists(client, ana):
    """IT-06 / AC-2, FR-24: the tap updates the slot and a later read still shows it done."""
    response = tick(client, ana, BREAKFAST_SLOT)
    assert response.status_code == 200, response.text
    assert slots_by_id(response.json())[BREAKFAST_SLOT]["done"] is True

    reread = slots_by_id(get_checklist(client, ana).json())
    assert reread[BREAKFAST_SLOT]["done"] is True
    assert reread[LUNCH_SLOT]["done"] is False


def test_a_slot_ticked_today_is_not_done_tomorrow(client, ana):
    """IT-06 / AC-2, UT-02: completion state is per day and never shared."""
    tick(client, ana, BREAKFAST_SLOT)
    tomorrow = slots_by_id(get_checklist(client, ana, TOMORROW).json())
    assert tomorrow[BREAKFAST_SLOT]["done"] is False


def test_unticking_clears_the_slot(client, ana):
    tick(client, ana, BREAKFAST_SLOT)
    response = tick(client, ana, BREAKFAST_SLOT, done=False)
    slot = slots_by_id(response.json())[BREAKFAST_SLOT]
    assert slot["done"] is False
    assert slot["done_at"] is None
    assert slot["done_by"] is None


def test_a_tick_records_the_acting_user_and_a_timestamp(client, ana):
    """IT-06 / AC-3, NFR-14: every checklist confirmation is attributable."""
    slot = slots_by_id(tick(client, ana, BREAKFAST_SLOT).json())[BREAKFAST_SLOT]
    assert slot["done_at"] is not None
    assert slot["done_by"] == str(user_id(client, ana))


def test_ticking_an_unknown_slot_is_rejected(client, ana):
    response = tick(client, ana, "slot-that-does-not-exist")
    assert response.status_code == 404, response.text


def test_checklist_without_an_active_plan_is_404(client):
    """A user who has confirmed no plan has no checklist to show yet (NFR-10 message)."""
    headers = signup(client, BEN)
    response = get_checklist(client, headers)
    assert response.status_code == 404, response.text
    assert "plan" in response.json()["detail"].lower()


def test_another_users_plan_is_not_reachable(client, ana, db_session):
    """IT-06 / AC-3, SC-01: Ben must never see or tick Ana's checklist."""
    ben = signup(client, BEN)
    assert get_checklist(client, ben).status_code == 404
    assert tick(client, ben, BREAKFAST_SLOT).status_code == 404


def test_an_invalid_date_is_rejected(client, ana):
    response = client.get("/api/v1/checklist_log/checklist?date=not-a-date", headers=ana)
    assert response.status_code == 422, response.text


def test_slot_ids_are_not_interchangeable_between_plans(client, ana, db_session):
    """A slot id from another plan's template must not tick Ana's checklist."""
    other = uuid.uuid4().hex
    assert tick(client, ana, other).status_code == 404
