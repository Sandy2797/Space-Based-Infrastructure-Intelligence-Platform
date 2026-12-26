"""Store versioned permit inputs and case checks. No data import or backfill."""
import sqlalchemy as sa
from alembic import op
from geoalchemy2 import Geometry

revision = "de91b603ad72"
down_revision = "c6a9d83f421e"
branch_labels = None
depends_on = None


def upgrade():
    pg = op.get_context().dialect.name == "postgresql"

    def polygon():
        return Geometry("MULTIPOLYGON", srid=4326, spatial_index=False) if pg else sa.JSON()

    op.create_table(
        "permit_source_versions",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("source_key", sa.String(120), nullable=False),
        sa.Column("version", sa.String(120), nullable=False),
        sa.Column("coverage", polygon(), nullable=False),
        sa.Column("activities", sa.JSON(none_as_null=True), nullable=False),
        sa.Column("coverage_from", sa.Date, nullable=False),
        sa.Column("coverage_to", sa.Date, nullable=False),
        sa.Column("time_zone", sa.String(80), nullable=False),
        sa.Column("refreshed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("fresh_until", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_complete", sa.Boolean, nullable=False, server_default=sa.false()),
        sa.UniqueConstraint("source_key", "version", name="uq_permit_source_version"),
        sa.CheckConstraint("coverage_from <= coverage_to", name="ck_permit_coverage_dates"),
        sa.CheckConstraint("refreshed_at < fresh_until", name="ck_permit_refresh_dates"),
        sa.CheckConstraint("length(trim(time_zone)) > 0", name="ck_permit_zone"),
    )
    op.create_index("idx_permit_source_versions_coverage_gist", "permit_source_versions", ['coverage'], postgresql_using="gist")
    if pg:
        op.create_check_constraint("ck_permit_source_versions_shape", "permit_source_versions",
                                   "NOT ST_IsEmpty(coverage) AND ST_IsValid(coverage) AND ST_CoveredBy(coverage, ST_MakeEnvelope(-180,-90,180,90,4326))")
    op.create_table(
        "permit_records",
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("source_version_id", sa.String(36), sa.ForeignKey("permit_source_versions.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("restricted_ref", sa.String(256), nullable=False),
        sa.Column("boundary", polygon(), nullable=False),
        sa.Column("classification", sa.String(64), nullable=False),
        sa.Column("activity", sa.String(64)),
        sa.Column("valid_from", sa.Date),
        sa.Column("valid_to", sa.Date),
        sa.UniqueConstraint("source_version_id", "id", name="uq_permit_record_version"),
        sa.CheckConstraint("length(trim(restricted_ref)) > 0 AND length(trim(classification)) > 0", name="ck_permit_restricted"),
    )
    op.create_index("idx_permit_records_boundary_gist", "permit_records", ['boundary'], postgresql_using="gist")
    if pg:
        op.create_check_constraint("ck_permit_records_shape", "permit_records",
                                   "NOT ST_IsEmpty(boundary) AND ST_IsValid(boundary) AND ST_CoveredBy(boundary, ST_MakeEnvelope(-180,-90,180,90,4326))")
    op.create_table(
        "permit_checks",
        sa.Column("case_id", sa.String(36), sa.ForeignKey("cases.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("attempt_no", sa.Integer, primary_key=True),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("checked_at", sa.DateTime(timezone=True)),
        sa.Column("source_version_id", sa.String(36), sa.ForeignKey("permit_source_versions.id", ondelete="RESTRICT")),
        sa.Column("record_id", sa.String(36)),
        sa.Column("status", sa.String(30), nullable=False),
        sa.Column("reason", sa.String(80), nullable=False),
        sa.Column("rule_version", sa.String(40), nullable=False),
        sa.ForeignKeyConstraint(["source_version_id", "record_id"], ["permit_records.source_version_id", "permit_records.id"], name="fk_permit_check_version_record", ondelete="RESTRICT"),
        sa.CheckConstraint("attempt_no > 0", name="ck_permit_attempt"),
        sa.CheckConstraint("length(trim(reason)) > 0 AND length(trim(rule_version)) > 0", name="ck_permit_reason"),
        sa.CheckConstraint(
            "(status IN ('matched','mismatch') AND source_version_id IS NOT NULL AND record_id IS NOT NULL AND checked_at IS NOT NULL) OR "
            "(status='no_record' AND source_version_id IS NOT NULL AND record_id IS NULL AND checked_at IS NOT NULL) OR "
            "(status='insufficient_data' AND record_id IS NULL) OR "
            "(status='not_applicable' AND record_id IS NULL AND checked_at IS NULL)",
            name="ck_permit_result",
        ),
    )
    op.create_index("ix_permit_check_record", "permit_checks", ['source_version_id', 'record_id'])

def downgrade():
    op.drop_table("permit_checks")
    op.drop_table("permit_records")
    op.drop_table("permit_source_versions")
