from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import CheckConstraint, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, validates

from app.db.database import Base

USER_ROLES = ("admin", "analyst", "reviewer")
USER_STATUSES = ("active", "inactive", "suspended")


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class UserDB(Base):
    __tablename__ = "users"

    __table_args__ = (
        CheckConstraint(
            "role IN ('admin', 'analyst', 'reviewer')",
            name="ck_users_role",
        ),
        CheckConstraint(
            "status IN ('active', 'inactive', 'suspended')",
            name="ck_users_status",
        ),
        CheckConstraint("email = lower(email)", name="ck_users_email_lower"),
    )

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    email: Mapped[str] = mapped_column(
        String(254), nullable=False, unique=True
    )
    # A password hash only. Never store a plaintext password.
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    # No default: every account gets its role explicitly.
    role: Mapped[str] = mapped_column(String(20), nullable=False)
    # New accounts are inactive until someone activates them explicitly.
    status: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        default="inactive",
        server_default="inactive",
    )
    # Incrementing this value invalidates every previously issued access token.
    token_version: Mapped[int] = mapped_column(
        Integer,
        CheckConstraint("token_version >= 0", name="ck_users_token_version_nonnegative"),
        nullable=False,
        default=0,
        server_default="0",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=utc_now,
        onupdate=utc_now,
    )

    @property
    def can_authenticate(self) -> bool:
        """Only active accounts may log in or use protected endpoints."""
        return self.status == "active"

    @validates("email")
    def normalize_email(self, _key: str, value: str) -> str:
        return value.strip().lower()
