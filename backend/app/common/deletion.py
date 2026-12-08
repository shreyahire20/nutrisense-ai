"""Deleting an upload and everything derived from it (NFR-12; specs/NUTRI-15.md AC-1 – AC-3).

Rows that hang off a meal or a plan by foreign key cascade on their own. Quick-tap responses do
not: `linked_entity_id` is a loose reference with no constraint behind it (CONTEXT.md §6.2), so
they are removed here explicitly rather than left pointing at something that no longer exists.
"""

import uuid

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.models import QuickTapResponse
from app.models.enums import LinkedEntityType


def delete_quick_tap_responses(
    db: Session, user_id: uuid.UUID, entity_type: LinkedEntityType, entity_id: uuid.UUID
) -> None:
    db.execute(
        delete(QuickTapResponse).where(
            QuickTapResponse.user_id == user_id,
            QuickTapResponse.linked_entity_type == entity_type,
            QuickTapResponse.linked_entity_id == entity_id,
        )
    )
