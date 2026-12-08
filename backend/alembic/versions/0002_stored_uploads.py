"""Uploads kept in the database for serverless hosting (WP9 deployment, NFR-07).

Adds `stored_uploads`, used only when UPLOAD_STORAGE=database. The disk backend and every
existing table are unchanged.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-08 18:00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "stored_uploads",
        sa.Column("ref", sa.Text(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("data", sa.LargeBinary(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("ref"),
    )
    op.create_index(op.f("ix_stored_uploads_user_id"), "stored_uploads", ["user_id"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_stored_uploads_user_id"), table_name="stored_uploads")
    op.drop_table("stored_uploads")
