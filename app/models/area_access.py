from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base


class AreaAccessDB(Base):
    """Current analyst grants only. Revocation removes the row."""

    __tablename__ = "user_monitoring_area_access"
    __table_args__ = (
        Index("ix_area_access_area_user", "monitoring_area_id", "user_id"),
    )

    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), primary_key=True)
    monitoring_area_id: Mapped[int] = mapped_column(
        ForeignKey("monitoring_areas.id"), primary_key=True
    )
    granted_by_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    granted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
