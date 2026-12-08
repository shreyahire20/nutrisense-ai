"""Quick-Tap Service endpoints (CONTEXT.md §7): ask one contextual question, store the tap.

Two rules shape this module. FR-25: at most one question per triggering event — `next` offers a
single question the first time it is asked about an entity, and None ever after. NFR-09:
tap-only — the request carries an `option_value` that must appear in the
question's own option list, so there is no field a user could type into. See specs/NUTRI-14.md.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.auth.dependencies import CurrentUser
from app.db import get_db
from app.models import DietPlan, MealLog, QuickTapResponse
from app.models.enums import LinkedEntityType
from app.quick_tap import catalogue
from app.quick_tap.catalogue import Question, Trigger
from app.quick_tap.schemas import (
    NextQuestionOut,
    OptionOut,
    QuestionOut,
    QuestionsOut,
    ResponseCreate,
    ResponseOut,
    ResponsesOut,
)

router = APIRouter(prefix="/api/v1/quick_tap", tags=["quick_tap"])

UNKNOWN_QUESTION = "That question is no longer available."
UNKNOWN_ENTITY = "We couldn't find what this question refers to."


def _question_out(question: Question) -> QuestionOut:
    return QuestionOut(
        id=question.id,
        trigger=question.trigger,
        prompt=question.prompt,
        options=[OptionOut(value=o.value, label=o.label) for o in question.options],
    )


def _answered_question_ids(
    db: Session, user_id: uuid.UUID, entity_type: LinkedEntityType, entity_id: uuid.UUID
) -> set[str]:
    return set(
        db.scalars(
            select(QuickTapResponse.question_id).where(
                QuickTapResponse.user_id == user_id,
                QuickTapResponse.linked_entity_type == entity_type,
                QuickTapResponse.linked_entity_id == entity_id,
            )
        )
    )


def _assert_owns_entity(
    db: Session, user_id: uuid.UUID, entity_type: LinkedEntityType, entity_id: uuid.UUID
) -> None:
    """A question may only be attached to something the caller owns (SC-01).

    `day` has no row of its own — the day belongs to whoever is asking — so ownership is
    already guaranteed by storing and reading responses under `user_id`.
    """
    if entity_type is LinkedEntityType.day:
        return
    model = MealLog if entity_type is LinkedEntityType.meal_log else DietPlan
    owned = db.scalar(select(model.id).where(model.id == entity_id, model.user_id == user_id))
    if owned is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, UNKNOWN_ENTITY)


@router.get("/questions", response_model=QuestionsOut)
def list_questions(user: CurrentUser) -> QuestionsOut:
    """NFR-09: the whole catalogue, so the SPA can render taps and never a text input."""
    return QuestionsOut(questions=[_question_out(q) for q in catalogue.QUESTIONS])


@router.get("/next", response_model=NextQuestionOut)
def next_question(
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    trigger: Trigger,
    linked_entity_type: LinkedEntityType,
    linked_entity_id: uuid.UUID,
) -> NextQuestionOut:
    """FR-25: the one question to ask for this triggering event, or none if it is answered.

    "At most one question per triggering event" is literal: once this entity has any answer for
    this trigger, there is nothing more to ask about it, even though the catalogue holds several
    questions for the trigger. Which one a given event gets is picked deterministically from the
    entity id, so a user logging several meals is not asked the same thing every time.
    """
    _assert_owns_entity(db, user.id, linked_entity_type, linked_entity_id)
    questions = catalogue.questions_for(trigger)
    if not questions:
        return NextQuestionOut(question=None)
    answered = _answered_question_ids(db, user.id, linked_entity_type, linked_entity_id)
    if answered & {question.id for question in questions}:
        return NextQuestionOut(question=None)
    return NextQuestionOut(question=_question_out(questions[linked_entity_id.int % len(questions)]))


def _response_out(row: QuickTapResponse) -> ResponseOut:
    return ResponseOut(
        id=row.id,
        question_id=row.question_id,
        response=row.response,
        linked_entity_type=row.linked_entity_type,
        linked_entity_id=row.linked_entity_id,
        created_at=row.created_at,
    )


@router.post("/responses", response_model=ResponseOut, status_code=status.HTTP_201_CREATED)
def create_response(
    payload: ResponseCreate,
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
) -> ResponseOut:
    """FR-26, NFR-09: store one tapped answer against the meal or day it relates to."""
    try:
        question = catalogue.question_by_id(payload.question_id)
    except KeyError:
        raise HTTPException(status.HTTP_404_NOT_FOUND, UNKNOWN_QUESTION) from None
    try:
        option = catalogue.validate_option(question, payload.option_value)
    except ValueError as error:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from None

    _assert_owns_entity(db, user.id, payload.linked_entity_type, payload.linked_entity_id)

    row = QuickTapResponse(
        id=uuid.uuid4(),
        user_id=user.id,
        question_id=question.id,
        response={"value": option.value, "label": option.label},
        linked_entity_type=payload.linked_entity_type,
        linked_entity_id=payload.linked_entity_id,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _response_out(row)


@router.get("/responses", response_model=ResponsesOut)
def list_responses(
    user: CurrentUser,
    db: Annotated[Session, Depends(get_db)],
    linked_entity_id: Annotated[uuid.UUID | None, Query()] = None,
) -> ResponsesOut:
    """FR-26: the caller's stored answers, optionally just those for one meal or day."""
    query = select(QuickTapResponse).where(QuickTapResponse.user_id == user.id)
    if linked_entity_id is not None:
        query = query.where(QuickTapResponse.linked_entity_id == linked_entity_id)
    rows = db.scalars(query.order_by(QuickTapResponse.created_at.asc()))
    return ResponsesOut(responses=[_response_out(row) for row in rows])
