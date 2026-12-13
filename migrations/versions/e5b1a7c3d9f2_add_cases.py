"""Add verification cases, decisions, detection footprint and forecast.

Revision ID: e5b1a7c3d9f2
Revises: 39fd871ba391
"""

from alembic import op
import sqlalchemy as sa
from geoalchemy2 import Geometry


revision = "e5b1a7c3d9f2"
down_revision = "39fd871ba391"
branch_labels = None
depends_on = None


def upgrade() -> None:
    footprint_type = sa.JSON().with_variant(
        Geometry(geometry_type="POLYGON", srid=4326, spatial_index=False),
        "postgresql",
    )
    op.add_column(
        "detections", sa.Column("footprint", footprint_type, nullable=True)
    )
    op.add_column("detections", sa.Column("forecast", sa.JSON(), nullable=True))

    op.create_table(
        "cases",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "detection_id",
            sa.String(36),
            sa.ForeignKey("detections.id", ondelete="CASCADE"),
            nullable=False,
            unique=True,
        ),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("recommendation", sa.JSON(), nullable=False),
        sa.Column("priority_score", sa.Float(), nullable=True),
        sa.Column("band", sa.String(10), nullable=True),
        sa.Column("permit_status", sa.String(30), nullable=False),
        sa.Column("nearest_asset", sa.JSON(), nullable=True),
        sa.Column("assigned_reviewer_id", sa.String(36), nullable=True),
        sa.CheckConstraint(
            "status IN ('new', 'needs_more_information', 'ready_for_review', "
            "'in_review', 'awaiting_verification', 'confirmed_change', "
            "'dismissed', 'closed')",
            name="ck_cases_status",
        ),
    )
    op.create_index("ix_cases_status", "cases", ["status"])

    op.create_table(
        "case_decisions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "case_id",
            sa.String(36),
            sa.ForeignKey("cases.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reviewer_id", sa.String(36), nullable=True),
        sa.Column("decision", sa.String(30), nullable=False),
        sa.Column("chosen_action", sa.String(2), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("from_status", sa.String(30), nullable=False),
        sa.Column("to_status", sa.String(30), nullable=False),
        sa.Column("recommendation_snapshot", sa.JSON(), nullable=False),
    )
    op.create_index(
        "ix_case_decisions_case_id", "case_decisions", ["case_id"]
    )


def downgrade() -> None:
    op.drop_table("case_decisions")
    op.drop_table("cases")
    op.drop_column("detections", "forecast")
    op.drop_column("detections", "footprint")
