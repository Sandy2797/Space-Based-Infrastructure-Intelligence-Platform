"""Add infrastructure asset criticality.

Revision ID: d4a7c91e2f60
Revises: 085ea6243c38
"""

from alembic import op
import sqlalchemy as sa


revision = "d4a7c91e2f60"
down_revision = "085ea6243c38"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "infrastructure_assets",
        sa.Column("criticality", sa.Integer(), nullable=True),
    )

    op.create_check_constraint(
        "ck_infrastructure_assets_criticality",
        "infrastructure_assets",
        "criticality IS NULL OR criticality BETWEEN 1 AND 5",
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_infrastructure_assets_criticality",
        "infrastructure_assets",
        type_="check",
    )
    op.drop_column("infrastructure_assets", "criticality")