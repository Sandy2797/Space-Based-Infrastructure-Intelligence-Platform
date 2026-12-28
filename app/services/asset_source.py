"""Internal registry operations. No routes, schema creation, or implicit commits."""
from datetime import datetime, timezone
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints
from shapely.geometry import shape
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.db.spatial import from_storage, to_storage
from app.models.asset_source import SourceDecision, SourceLink, SourceVersion
from app.models.infrastructure_asset import InfrastructureAssetDB
from app.models.monitoring_area import MonitoringAreaDB
from app.models.user import UserDB
from app.schemas.infrastructure_asset import InfrastructureAssetCreate
from app.services.asset_identity import duplicate_exists

DRAFT = ("Hold", "Keep for verification", "Exclude")
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
# Server-owned source clearance: area, namespace, feature ID, snapshot digest.
Clearance = frozenset[tuple[int, str, str, str]]


class Candidate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    area_id: int = Field(gt=0, strict=True)
    namespace: str = Field(pattern=r"^[a-z][a-z0-9_.-]{0,63}$")
    feature_id: Text = Field(max_length=128)
    snapshot: str = Field(pattern=r"^[0-9a-f]{64}$")
    retrieved_at: AwareDatetime
    attribution: Text
    original_name: str
    asset_type: Text = Field(max_length=80)
    original_crs: str
    geometry: dict


def _admin(db, actor_id):
    query = select(UserDB).filter_by(id=actor_id)
    if db.get_bind().engine.url.username != "pilot_prod_21k":
        query = query.with_for_update(read=True)
    actor = db.scalar(query.execution_options(populate_existing=True))
    if not actor or actor.role != "admin" or not actor.can_authenticate:
        raise PermissionError("An active administrator is required")


def _area(db, area_id):
    bind = db.get_bind()
    # Serialize both hosted writers without granting production UPDATE on areas.
    if bind.dialect.name == "postgresql":
        db.execute(text("SELECT pg_advisory_xact_lock(21889, :area)"), {"area": area_id})
    query = select(MonitoringAreaDB).filter_by(id=area_id)
    if bind.engine.url.username != "pilot_prod_21k":
        query = query.with_for_update(key_share=True)
    area = db.scalar(query.execution_options(populate_existing=True))
    if area is None:
        raise ValueError("Unknown area")
    return area


def _prepare(db, area, source):
    item = InfrastructureAssetCreate(
        monitoring_area_id=area.id, asset_name=source.original_name,
        asset_type=source.asset_type, crs=source.original_crs, location=source.geometry,
    )
    location = to_storage(item.location, db, source_crs=item.crs)
    if not shape(from_storage(area.geometry)).covers(shape(from_storage(location))):
        raise ValueError("Outside monitoring area")
    return item, location


def _identity(source):
    return source.area_id, source.namespace, source.feature_id


def _latest(db, source):
    return db.scalar(select(SourceVersion).filter_by(
        area_id=source.area_id, namespace=source.namespace, feature_id=source.feature_id
    ).order_by(SourceVersion.id.desc()).limit(1).execution_options(populate_existing=True))


def _utc(value: datetime):
    # SQLite drops the timezone on read. All writes are UTC.
    return value.astimezone(timezone.utc) if value.tzinfo else value.replace(tzinfo=timezone.utc)


def stage(db: Session, item: Candidate, *, actor_id: str) -> int:
    """Input must come from a verified snapshot parser. Preserve its raw geometry."""
    _admin(db, actor_id)
    area = _area(db, item.area_id)
    _prepare(db, area, item)
    values = item.model_dump(mode="json")
    values["retrieved_at"] = _utc(item.retrieved_at)
    previous = _latest(db, item)
    if previous:
        if previous.snapshot == item.snapshot:
            if any(getattr(previous, k) != v for k, v in values.items() if k != "retrieved_at"):
                raise ValueError("Snapshot content changed")
            return previous.id
        if values["retrieved_at"] <= _utc(previous.retrieved_at):
            raise ValueError("Stale snapshot")
        seen = db.scalar(select(SourceVersion.id).filter_by(
            area_id=item.area_id, namespace=item.namespace, feature_id=item.feature_id,
            snapshot=item.snapshot))
        if seen is not None:
            raise ValueError("Superseded snapshot")
    row = SourceVersion(**values)
    db.add(row)
    db.flush()
    return row.id


def _current(db, version_id, actor_id):
    _admin(db, actor_id)
    source = db.get(SourceVersion, version_id)
    if source is None:
        raise ValueError("Unknown source version")
    area = _area(db, source.area_id)
    latest = _latest(db, source)
    if latest is None or latest.id != version_id:
        raise ValueError("Superseded snapshot")
    return area, latest


def review(db: Session, version_id: int, *, actor_id: str,
           decision: Literal["Hold", "Keep for verification", "Exclude", "Approve"],
           evidence: str, cleared: Clearance = frozenset()) -> int:
    _, source = _current(db, version_id, actor_id)
    if decision not in (*DRAFT, "Approve") or not evidence.strip():
        raise ValueError("Decision and evidence required")
    if decision == "Approve" and (*_identity(source), source.snapshot) not in cleared:
        raise PermissionError("Source has no clearance")
    entry = SourceDecision(version_id=version_id, reviewer_id=actor_id,
                           decision=decision, evidence=evidence.strip())
    db.add(entry)
    db.flush()
    return entry.id


def register(db: Session, version_id: int, *, actor_id: str,
             cleared: Clearance = frozenset()) -> int:
    """Return the linked asset ID. Never change existing records on replay."""
    area, source = _current(db, version_id, actor_id)
    identity = _identity(source)
    decision = db.scalar(select(SourceDecision).filter_by(version_id=version_id)
                         .order_by(SourceDecision.id.desc()).limit(1)
                         .execution_options(populate_existing=True))
    if not decision or decision.decision != "Approve":
        raise PermissionError("Current approval required")
    if (*identity, source.snapshot) not in cleared:
        raise PermissionError("Source has no clearance")
    _admin(db, decision.reviewer_id)
    link = db.get(SourceLink, identity)
    if link:
        if db.get(SourceDecision, link.decision_id).version_id != version_id:
            raise ValueError("Existing source link needs reconciliation")
        return link.asset_id
    item, location = _prepare(db, area, source)
    if duplicate_exists(db, item, location):
        raise ValueError("Possible duplicate requires reconciliation")
    with db.begin_nested():
        asset = InfrastructureAssetDB(monitoring_area_id=area.id, asset_name=item.asset_name,
                                      asset_type=item.asset_type, location=location, criticality=None)
        db.add(asset)
        db.flush()
        db.add(SourceLink(area_id=area.id, namespace=source.namespace,
                          feature_id=source.feature_id, decision_id=decision.id,
                          asset_id=asset.id, imported_by=actor_id))
        db.flush()
    return asset.id
