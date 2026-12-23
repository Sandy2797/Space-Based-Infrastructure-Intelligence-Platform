"""Add current monitoring-area grants. No automatic access for existing users."""

from alembic import op
import sqlalchemy as sa

revision = "c6a9d83f421e"
down_revision = "b9e4f1a2c6d8"
branch_labels = None
depends_on = None

TABLE = "user_monitoring_area_access"


def upgrade():
    op.create_table(
        TABLE,
        sa.Column("user_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("monitoring_area_id", sa.Integer(), sa.ForeignKey("monitoring_areas.id"),
                  nullable=False),
        sa.Column("granted_by_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("granted_at", sa.DateTime(timezone=True), server_default=sa.func.now(),
                  nullable=False),
        sa.PrimaryKeyConstraint("user_id", "monitoring_area_id"),
    )
    op.create_index("ix_area_access_area_user", TABLE, ["monitoring_area_id", "user_id"])


def downgrade():
    op.drop_table(TABLE)
