import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, Enum, ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, TimestampMixin
from app.models.enums import MealSource, MealStatus


class MealLog(TimestampMixin, Base):
    """One meal (FR-11). Stays `pending` until the user confirms (FR-08, NFR-04).

    `created_by` records the acting user for auditability (NFR-14).
    """

    __tablename__ = "meal_logs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False, index=True
    )
    source: Mapped[MealSource] = mapped_column(Enum(MealSource, name="meal_source"), nullable=False)
    image_ref: Mapped[str | None] = mapped_column(Text)
    total_nutrition: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    status: Mapped[MealStatus] = mapped_column(
        Enum(MealStatus, name="meal_status"), nullable=False, default=MealStatus.pending
    )
    logged_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_by: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    user = relationship("User", foreign_keys=[user_id])
    created_by_user = relationship("User", foreign_keys=[created_by])
    items = relationship("FoodItem", back_populates="meal_log", cascade="all, delete-orphan")
