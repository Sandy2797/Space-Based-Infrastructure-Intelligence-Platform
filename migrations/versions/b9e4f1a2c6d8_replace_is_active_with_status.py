"""Replace users.is_active with a three-value status.

Revision ID: b9e4f1a2c6d8
Revises: a7d3e9c5b1f4
"""

from alembic import op
import sqlalchemy as sa


revision = "b9e4f1a2c6d8"
down_revision = "a7d3e9c5b1f4"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(
            sa.Column(
                "status",
                sa.String(20),
                nullable=False,
                server_default="inactive",
            )
        )

    # Keep existing accounts as they were.
    op.execute("UPDATE users SET status = 'active' WHERE is_active")

    with op.batch_alter_table("users") as batch:
        batch.create_check_constraint(
            "ck_users_status",
            "status IN ('active', 'inactive', 'suspended')",
        )
        batch.drop_column("is_active")


def downgrade() -> None:
    with op.batch_alter_table("users") as batch:
        batch.add_column(
            sa.Column(
                "is_active",
                sa.Boolean(),
                nullable=False,
                server_default=sa.false(),
            )
        )

    # A suspended account stays locked out after a downgrade.
    op.execute("UPDATE users SET is_active = (status = 'active')")

    with op.batch_alter_table("users") as batch:
        batch.drop_constraint("ck_users_status", type_="check")
        batch.drop_column("status")
