import uuid
from typing import Any

from sqlalchemy import Enum, ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, CreatedAtMixin
from app.models.enums import LinkedEntityType


class QuickTapResponse(CreatedAtMixin, Base):
    """Tap-only answer to a contextual question (FR-25), linked to a meal or day (FR-26)."""

    __tablename__ = "quick_tap_responses"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )
    question_id: Mapped[str] = mapped_column(Text, nullable=False)
    response: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    linked_entity_type: Mapped[LinkedEntityType | None] = mapped_column(
        Enum(LinkedEntityType, name="linked_entity_type")
    )
    linked_entity_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))

    user = relationship("User")
