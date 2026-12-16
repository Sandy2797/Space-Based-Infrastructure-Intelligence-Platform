"""Add case events for recommendation history.

Revision ID: a7d3e9c5b1f4
Revises: f2c8d4a1b7e6
"""

from alembic import op
import sqlalchemy as sa


revision = "a7d3e9c5b1f4"
down_revision = "f2c8d4a1b7e6"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "case_events",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column(
            "case_id",
            sa.String(36),
            sa.ForeignKey("cases.id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("event_type", sa.String(40), nullable=False),
        sa.Column(
            "actor_id",
            sa.String(36),
            sa.ForeignKey(
                "users.id",
                name="fk_case_events_actor_id_users",
                ondelete="RESTRICT",
            ),
            nullable=True,
        ),
        sa.Column("from_status", sa.String(30), nullable=False),
        sa.Column("to_status", sa.String(30), nullable=False),
        sa.Column("details", sa.JSON(), nullable=False),
    )
    op.create_index("ix_case_events_case_id", "case_events", ["case_id"])


def downgrade() -> None:
    op.drop_index("ix_case_events_case_id", table_name="case_events")
    op.drop_table("case_events")
