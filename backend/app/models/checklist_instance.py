import uuid
from datetime import date
from typing import Any

from sqlalchemy import Date, ForeignKey, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, TimestampMixin


class ChecklistInstance(TimestampMixin, Base):
    """The plan's tasks for one specific day (FR-23, FR-24). One per plan per day (UT-02)."""

    __tablename__ = "checklist_instances"
    __table_args__ = (UniqueConstraint("plan_id", "date", name="uq_checklist_instance_plan_date"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    plan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("diet_plans.id", ondelete="CASCADE"), nullable=False
    )
    date: Mapped[date] = mapped_column(Date, nullable=False)
    slot_statuses: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, server_default=text("'{}'::jsonb")
    )

    plan = relationship("DietPlan", back_populates="instances")
