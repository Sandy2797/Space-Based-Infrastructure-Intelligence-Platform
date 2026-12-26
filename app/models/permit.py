"""Internal permit tables. No permit references in ordinary case responses."""
import sqlalchemy as sa

from app.db.database import Base
from app.db.spatial import geojson_column


class PermitSourceVersionDB(Base):
    __tablename__ = "permit_source_versions"
    id = sa.Column(sa.String(36), primary_key=True)
    source_key = sa.Column(sa.String(120), nullable=False)
    version = sa.Column(sa.String(120), nullable=False)
    coverage = sa.Column(geojson_column("MULTIPOLYGON"), nullable=False)
    activities = sa.Column(sa.JSON(none_as_null=True), nullable=False)
    coverage_from = sa.Column(sa.Date, nullable=False)
    coverage_to = sa.Column(sa.Date, nullable=False)
    time_zone = sa.Column(sa.String(80), nullable=False)
    refreshed_at = sa.Column(sa.DateTime(timezone=True), nullable=False)
    fresh_until = sa.Column(sa.DateTime(timezone=True), nullable=False)
    is_complete = sa.Column(sa.Boolean, nullable=False, server_default=sa.false())
    __table_args__ = (
        sa.UniqueConstraint("source_key", "version", name="uq_permit_source_version"),
        sa.CheckConstraint("coverage_from <= coverage_to", name="ck_permit_coverage_dates"),
        sa.CheckConstraint("refreshed_at < fresh_until", name="ck_permit_refresh_dates"),
        sa.CheckConstraint("length(trim(time_zone)) > 0", name="ck_permit_zone"),
        sa.Index("idx_permit_source_versions_coverage_gist", "coverage", postgresql_using="gist"),
    )


class PermitRecordDB(Base):
    __tablename__ = "permit_records"
    id = sa.Column(sa.String(36), primary_key=True)
    source_version_id = sa.Column(sa.String(36), sa.ForeignKey("permit_source_versions.id", ondelete="RESTRICT"), nullable=False)
    restricted_ref = sa.Column(sa.String(256), nullable=False)
    boundary = sa.Column(geojson_column("MULTIPOLYGON"), nullable=False)
    classification = sa.Column(sa.String(64), nullable=False)
    activity = sa.Column(sa.String(64))
    valid_from = sa.Column(sa.Date)
    valid_to = sa.Column(sa.Date)
    __table_args__ = (
        sa.UniqueConstraint("source_version_id", "id", name="uq_permit_record_version"),
        sa.CheckConstraint("length(trim(restricted_ref)) > 0 AND length(trim(classification)) > 0", name="ck_permit_restricted"),
        sa.Index("idx_permit_records_boundary_gist", "boundary", postgresql_using="gist"),
    )


class PermitCheckDB(Base):
    __tablename__ = "permit_checks"
    case_id = sa.Column(sa.String(36), sa.ForeignKey("cases.id", ondelete="RESTRICT"), primary_key=True)
    attempt_no = sa.Column(sa.Integer, primary_key=True)
    evaluated_at = sa.Column(sa.DateTime(timezone=True), nullable=False)
    checked_at = sa.Column(sa.DateTime(timezone=True))
    source_version_id = sa.Column(sa.String(36), sa.ForeignKey("permit_source_versions.id", ondelete="RESTRICT"))
    record_id = sa.Column(sa.String(36))
    status = sa.Column(sa.String(30), nullable=False)
    reason = sa.Column(sa.String(80), nullable=False)
    rule_version = sa.Column(sa.String(40), nullable=False)
    __table_args__ = (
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
        sa.Index("ix_permit_check_record", "source_version_id", "record_id"),
    )
