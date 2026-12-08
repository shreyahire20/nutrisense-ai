import uuid

from sqlalchemy import ForeignKey, LargeBinary, Text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, CreatedAtMixin


class StoredUpload(CreatedAtMixin, Base):
    """An uploaded meal photo or diet-plan PDF kept in the database instead of on disk.

    Used when `UPLOAD_STORAGE=database` (serverless hosting such as Vercel, where the local disk
    does not survive between requests). `ref` is the same relative path the disk backend uses
    (`meals/<user_id>/<uuid>.<ext>`, `plans/<user_id>/<uuid>.pdf`); `data` is already encrypted
    with `UPLOAD_ENCRYPTION_KEY` (NFR-07) before it gets here.
    """

    __tablename__ = "stored_uploads"

    ref: Mapped[str] = mapped_column(Text, primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    data: Mapped[bytes] = mapped_column(LargeBinary, nullable=False)
