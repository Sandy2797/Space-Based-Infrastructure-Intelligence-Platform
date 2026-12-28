from datetime import datetime

from sqlalchemy import DateTime, Index, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class PasswordResetRateLimitDB(Base):
    """Privacy-preserving request timestamps used for shared reset throttling."""

    __tablename__ = "password_reset_rate_limits"
    __table_args__ = (
        Index(
            "ix_password_reset_rate_limits_bucket_window",
            "bucket_type",
            "bucket_hash",
            "attempted_at",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    bucket_type: Mapped[str] = mapped_column(String(8), nullable=False)
    bucket_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    attempted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
