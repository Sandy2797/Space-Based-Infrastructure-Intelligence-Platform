"""Add password recovery storage and per-user access-token versions.

Revision ID: e7c4a9b21d63
Revises: de91b603ad72
"""
from alembic import op
import sqlalchemy as sa


revision = "e7c4a9b21d63"
down_revision = "de91b603ad72"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Existing accounts receive version zero; new accounts use the same default.
    op.add_column(
        "users",
        sa.Column(\n            "token_version",\n            sa.Integer(),\n            sa.CheckConstraint("token_version >= 0", name="ck_users_token_version_nonnegative"),\n            nullable=False,\n            server_default="0",\n        ),
    )
    op.create_check_constraint(
        "ck_users_token_version_nonnegative",
        "users",
        "token_version >= 0",
    )

    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column(
            "user_id",
            sa.String(length=36),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index(
        "ix_password_reset_tokens_user_expires",
        "password_reset_tokens",
        ["user_id", "expires_at"],
    )

    op.create_table(
        "password_reset_rate_limits",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("bucket_type", sa.String(length=8), nullable=False),
        sa.Column("bucket_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "attempted_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_password_reset_rate_limits_bucket_window",
        "password_reset_rate_limits",
        ["bucket_type", "bucket_hash", "attempted_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_password_reset_rate_limits_bucket_window",
        table_name="password_reset_rate_limits",
    )
    op.drop_table("password_reset_rate_limits")
    op.drop_index(
        "ix_password_reset_tokens_user_expires",
        table_name="password_reset_tokens",
    )
    op.drop_table("password_reset_tokens")
    op.drop_constraint(
        "ck_users_token_version_nonnegative",
        "users",
        type_="check",
    )
    op.drop_column("users", "token_version")
