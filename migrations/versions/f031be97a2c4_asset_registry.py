"""Create the review registry after authentication. No imports or approvals."""
from alembic import op
import sqlalchemy as sa

revision = "f031be97a2c4"
down_revision = "e7c4a9b21d63"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "asset_source_versions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("area_id", sa.Integer, sa.ForeignKey("monitoring_areas.id"), nullable=False),
        sa.Column("namespace", sa.String(64), nullable=False),
        sa.Column("feature_id", sa.String(128), nullable=False),
        sa.Column("snapshot", sa.String(64), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attribution", sa.Text, nullable=False),
        sa.Column("original_name", sa.Text, nullable=False),
        sa.Column("asset_type", sa.String(80), nullable=False),
        sa.Column("original_crs", sa.Text, nullable=False),
        sa.Column("geometry", sa.JSON, nullable=False),
        sa.UniqueConstraint("area_id", "namespace", "feature_id", "snapshot"),
    )
    op.create_index("ix_source_identity", "asset_source_versions",
                    ["area_id", "namespace", "feature_id", "id"])
    op.create_table(
        "asset_source_decisions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("version_id", sa.Integer, sa.ForeignKey("asset_source_versions.id"), nullable=False),
        sa.Column("reviewer_id", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("decision", sa.String(24), nullable=False),
        sa.Column("evidence", sa.Text, nullable=False),
        sa.CheckConstraint("decision IN ('Keep for verification','Hold','Exclude','Approve')"),
        sa.CheckConstraint("length(trim(evidence)) > 0"),
    )
    op.create_index("ix_asset_source_decisions_version_id", "asset_source_decisions", ["version_id"])
    op.create_table(
        "asset_source_links",
        sa.Column("area_id", sa.Integer, sa.ForeignKey("monitoring_areas.id"), primary_key=True),
        sa.Column("namespace", sa.String(64), primary_key=True),
        sa.Column("feature_id", sa.String(128), primary_key=True),
        sa.Column("decision_id", sa.Integer, sa.ForeignKey("asset_source_decisions.id"), nullable=False, unique=True),
        sa.Column("asset_id", sa.Integer, sa.ForeignKey("infrastructure_assets.id"), nullable=False),
        sa.Column("imported_by", sa.String(36), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("imported_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade():
    for table in ("asset_source_links", "asset_source_decisions", "asset_source_versions"):
        if op.get_bind().execute(sa.text("SELECT 1 FROM " + table + " LIMIT 1")).first():
            raise RuntimeError("Registry contains records. Preserve data and roll forward.")
    for table in ("asset_source_links", "asset_source_decisions", "asset_source_versions"):
        op.drop_table(table)
