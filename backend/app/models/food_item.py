import uuid
from typing import Any

from sqlalchemy import Float, ForeignKey, Text
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base, CreatedAtMixin


class FoodItem(CreatedAtMixin, Base):
    """Detected or corrected item in a meal (FR-06–FR-10).

    `food_db_ref` holds the USDA FoodData Central id the nutrition values trace to (FR-10).
    """

    __tablename__ = "food_items"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    meal_log_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("meal_logs.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    label: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float | None] = mapped_column(Float)
    portion: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    nutrition: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    food_db_ref: Mapped[str | None] = mapped_column(Text)

    meal_log = relationship("MealLog", back_populates="items")
