"""Add users and link cases and decisions to them.

Revision ID: f2c8d4a1b7e6
Revises: e5b1a7c3d9f2
"""

from alembic import op
import sqlalchemy as sa


revision = "f2c8d4a1b7e6"
down_revision = "e5b1a7c3d9f2"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("email", sa.String(254), nullable=False, unique=True),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(120), nullable=True),
        sa.Column("role", sa.String(20), nullable=False),
        sa.Column(
            "is_active", sa.Boolean(), nullable=False, server_default=sa.true()
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "role IN ('admin', 'analyst', 'reviewer')", name="ck_users_role"
        ),
        sa.CheckConstraint("email = lower(email)", name="ck_users_email_lower"),
    )

    with op.batch_alter_table("cases") as batch:
        batch.create_foreign_key(
            "fk_cases_assigned_reviewer_id_users",
            "users",
            ["assigned_reviewer_id"],
            ["id"],
            ondelete="RESTRICT",
        )
        batch.create_index(
            "ix_cases_assigned_reviewer_id", ["assigned_reviewer_id"]
        )

    with op.batch_alter_table("case_decisions") as batch:
        batch.create_foreign_key(
            "fk_case_decisions_reviewer_id_users",
            "users",
            ["reviewer_id"],
            ["id"],
            ondelete="RESTRICT",
        )


def downgrade() -> None:
    with op.batch_alter_table("case_decisions") as batch:
        batch.drop_constraint(
            "fk_case_decisions_reviewer_id_users", type_="foreignkey"
        )

    with op.batch_alter_table("cases") as batch:
        batch.drop_index("ix_cases_assigned_reviewer_id")
        batch.drop_constraint(
            "fk_cases_assigned_reviewer_id_users", type_="foreignkey"
        )

    op.drop_table("users")
