"""Proposed source registry. Separate metadata until the coordinated migration."""
from datetime import datetime, timezone

import sqlalchemy as sa
from sqlalchemy.orm import DeclarativeBase

from app.models.infrastructure_asset import InfrastructureAssetDB
from app.models.monitoring_area import MonitoringAreaDB
from app.models.user import UserDB


class Registry(DeclarativeBase):
    pass


def now():
    return datetime.now(timezone.utc)


class SourceVersion(Registry):
    __tablename__ = "asset_source_versions"
    id = sa.Column(sa.Integer, primary_key=True)
    area_id = sa.Column(sa.ForeignKey(MonitoringAreaDB.id), nullable=False)
    namespace = sa.Column(sa.String(64), nullable=False)
    feature_id = sa.Column(sa.String(128), nullable=False)
    snapshot = sa.Column(sa.String(64), nullable=False)
    retrieved_at = sa.Column(sa.DateTime(timezone=True), nullable=False)
    attribution = sa.Column(sa.Text, nullable=False)
    original_name = sa.Column(sa.Text, nullable=False)
    asset_type = sa.Column(sa.String(80), nullable=False)
    original_crs = sa.Column(sa.Text, nullable=False)
    geometry = sa.Column(sa.JSON, nullable=False)
    __table_args__ = (
        sa.UniqueConstraint("area_id", "namespace", "feature_id", "snapshot"),
        sa.Index("ix_source_identity", "area_id", "namespace", "feature_id", "id"),
    )


class SourceDecision(Registry):
    __tablename__ = "asset_source_decisions"
    id = sa.Column(sa.Integer, primary_key=True)
    version_id = sa.Column(sa.ForeignKey(SourceVersion.id), index=True, nullable=False)
    reviewer_id = sa.Column(sa.ForeignKey(UserDB.id), nullable=False)
    decided_at = sa.Column(sa.DateTime(timezone=True), default=now, nullable=False)
    decision = sa.Column(sa.String(24), nullable=False)
    evidence = sa.Column(sa.Text, nullable=False)
    __table_args__ = (
        sa.CheckConstraint("decision IN ('Keep for verification','Hold','Exclude','Approve')"),
        sa.CheckConstraint("length(trim(evidence)) > 0"),
    )


class SourceLink(Registry):
    """One durable import receipt per source identity. Decision identifies version."""
    __tablename__ = "asset_source_links"
    area_id = sa.Column(sa.ForeignKey(MonitoringAreaDB.id), primary_key=True)
    namespace = sa.Column(sa.String(64), primary_key=True)
    feature_id = sa.Column(sa.String(128), primary_key=True)
    decision_id = sa.Column(sa.ForeignKey(SourceDecision.id), nullable=False, unique=True)
    asset_id = sa.Column(sa.ForeignKey(InfrastructureAssetDB.id), nullable=False)
    imported_by = sa.Column(sa.ForeignKey(UserDB.id), nullable=False)
    imported_at = sa.Column(sa.DateTime(timezone=True), default=now, nullable=False)
