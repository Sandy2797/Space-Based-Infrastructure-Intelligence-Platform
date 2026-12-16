"""add detection quality and change type constraints

Revision ID: 39fd871ba391
Revises: dcc51c65136b
Create Date: 2026-12-09 21:38:40.864886

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '39fd871ba391'
down_revision: Union[str, Sequence[str], None] = 'dcc51c65136b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    op.create_check_constraint(
        "ck_detections_quality_level",
        "detections",
        "quality_level IN ('good', 'fair', 'poor', 'unknown')",
    )

    op.create_check_constraint(
        "ck_detections_change_type",
        "detections",
        "change_type IS NULL OR change_type IN "
        "('construction', 'demolition', 'land_disturbance', 'other')",
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.drop_constraint(
        "ck_detections_change_type",
        "detections",
        type_="check",
    )

    op.drop_constraint(
        "ck_detections_quality_level",
        "detections",
        type_="check",
    )
