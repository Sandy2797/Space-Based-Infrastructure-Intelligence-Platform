from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.database import Base
from app.models.user import UserDB  # noqa: F401  (foreign key target)


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class CaseDB(Base):
    __tablename__ = "cases"

    __table_args__ = (
        CheckConstraint(
            "status IN ('new', 'needs_more_information', 'ready_for_review', "
            "'in_review', 'awaiting_verification', 'confirmed_change', "
            "'dismissed', 'closed')",
            name="ck_cases_status",
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    # One detection = one case.
    detection_id: Mapped[str] = mapped_column(
        ForeignKey("detections.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    status: Mapped[str] = mapped_column(String(30), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    recommendation: Mapped[dict] = mapped_column(JSON, nullable=False)
    # Copied out of the recommendation so lists can filter and sort.
    priority_score: Mapped[float | None] = mapped_column(Float, nullable=True)
    band: Mapped[str | None] = mapped_column(String(10), nullable=True)
    permit_status: Mapped[str] = mapped_column(String(30), nullable=False)
    # Snapshot of the asset the recommendation was based on.
    nearest_asset: Mapped[dict | None] = mapped_column(
        JSON(none_as_null=True), nullable=True
    )
    assigned_reviewer_id: Mapped[str | None] = mapped_column(
        ForeignKey(
            "users.id",
            name="fk_cases_assigned_reviewer_id_users",
            ondelete="RESTRICT",
        ),
        nullable=True,
        index=True,
    )


class CaseDecisionDB(Base):
    __tablename__ = "case_decisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    case_id: Mapped[str] = mapped_column(
        ForeignKey("cases.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    decided_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    # Stays null until authentication is integrated.
    reviewer_id: Mapped[str | None] = mapped_column(
        ForeignKey(
            "users.id",
            name="fk_case_decisions_reviewer_id_users",
            ondelete="RESTRICT",
        ),
        nullable=True,
    )
    decision: Mapped[str] = mapped_column(String(30), nullable=False)
    chosen_action: Mapped[str | None] = mapped_column(String(2), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    from_status: Mapped[str] = mapped_column(String(30), nullable=False)
    to_status: Mapped[str] = mapped_column(String(30), nullable=False)
    recommendation_snapshot: Mapped[dict] = mapped_column(JSON, nullable=False)


class CaseEventDB(Base):
    """History that is not a decision. Decisions live in case_decisions."""

    __tablename__ = "case_events"

    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    case_id: Mapped[str] = mapped_column(
        ForeignKey("cases.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    # Stays null until authentication is integrated.
    actor_id: Mapped[str | None] = mapped_column(
        ForeignKey(
            "users.id",
            name="fk_case_events_actor_id_users",
            ondelete="RESTRICT",
        ),
        nullable=True,
    )
    from_status: Mapped[str] = mapped_column(String(30), nullable=False)
    to_status: Mapped[str] = mapped_column(String(30), nullable=False)
    details: Mapped[dict] = mapped_column(JSON, nullable=False)
