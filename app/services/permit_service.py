"""Internal permit evidence checks. No public route or automatic source selection."""
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from geoalchemy2.shape import from_shape
from shapely.errors import ShapelyError
from shapely.geometry import shape
from sqlalchemy import func, select
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

from app.db.spatial import from_storage
from app.models.case import CaseDB, CaseEventDB
from app.services.permit_policy import approved_versions
from app.models.detection import DetectionDB
from app.models.permit import PermitCheckDB, PermitRecordDB, PermitSourceVersionDB

ACTIVITIES = ("construction", "demolition")


@dataclass(frozen=True)
class Result:
    reason: str
    status: str = "insufficient_data"
    record_id: str | None = None


def _polygon(value):
    try:
        geom = shape(from_storage(value))
        if (geom.geom_type in ("Polygon", "MultiPolygon") and not geom.is_empty
                and geom.is_valid and not geom.has_z):
            west, south, east, north = geom.bounds
            if -180 <= west <= east <= 180 and -90 <= south <= north <= 90:
                return geom
    except (AttributeError, TypeError, ValueError, IndexError, KeyError, ShapelyError):
        pass
    return None


def _scope(detection):
    if detection.origin_category == "uncertain":
        return Result("origin_unresolved", "not_applicable")
    if detection.origin_category == "natural":
        return Result("outside_scope", "not_applicable")
    if detection.origin_category != "human_made":
        return Result("unknown_origin")
    if not detection.change_type:
        return Result("type_unknown")
    if detection.change_type not in ACTIVITIES:
        return Result("outside_scope", "not_applicable")
    if detection.observed_at is None:
        return Result("missing_date")
    raw = detection.footprint if detection.footprint is not None else detection.geometry
    if raw is None or (detection.footprint is None and
                       from_storage(raw).get("type") not in ("Polygon", "MultiPolygon")):
        return Result("no_polygon")
    geom = _polygon(raw)
    return geom if geom is not None else Result("bad_polygon")


def _utc(value, sqlite):
    # SQLite drops offsets on read. Test fixtures store UTC.
    if value.tzinfo is None:
        if not sqlite:
            raise ValueError("Expected an aware database timestamp")
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _candidates(version_id, footprint, postgres):
    r = PermitRecordDB
    query = select(r.id, r.boundary, r.activity, r.valid_from, r.valid_to).where(
        r.source_version_id == version_id
    )
    if postgres:
        query = query.where(func.ST_Intersects(
            r.boundary, from_shape(footprint, srid=4326)
        )).limit(2)
    return query


def _search(db, source, detection, footprint, now):
    sqlite = db.get_bind().dialect.name == "sqlite"
    if not source.is_complete:
        return Result("coverage_unknown")
    if not _utc(source.refreshed_at, sqlite) <= now < _utc(source.fresh_until, sqlite):
        return Result("stale_source")
    try:
        zone = ZoneInfo(source.time_zone)
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        return Result("unknown_zone")
    observed = _utc(detection.observed_at, sqlite).astimezone(zone).date()
    coverage = _polygon(source.coverage)
    if coverage is None or not coverage.covers(footprint):
        return Result("outside_coverage")
    if not isinstance(source.activities, list) or detection.change_type not in source.activities:
        return Result("outside_activity_scope")
    if not source.coverage_from <= observed <= source.coverage_to:
        return Result("outside_date_scope")

    # Never prefilter on activity or dates. Conflicts are evidence too.
    hit = None
    for row in db.execute(_candidates(source.id, footprint, not sqlite)):
        boundary = _polygon(row.boundary)
        if boundary is None:
            return Result("invalid_record_geometry")
        if boundary.intersects(footprint):
            if hit is not None:
                return Result("multiple_candidates")
            hit = row, boundary
        elif not sqlite:
            return Result("spatial_disagreement")
    if hit is None:
        return Result("complete_no_intersection", "no_record")
    record, boundary = hit
    if boundary.touches(footprint):
        return Result("boundary_only")
    if not boundary.covers(footprint):
        return Result("partial_overlap")
    if record.activity not in ACTIVITIES or not record.valid_from or not record.valid_to:
        return Result("incomplete_record")
    if record.valid_from > record.valid_to:
        return Result("inverted_interval")
    if record.activity != detection.change_type:
        return Result("activity_conflict", "mismatch", record.id)
    if not record.valid_from <= observed <= record.valid_to:
        return Result("date_conflict", "mismatch", record.id)
    return Result("compatible", "matched", record.id)


def append_check(db: Session, case_id: str, *, version_id: str | None = None,
                 may_search: Callable[[str, str], bool] | None = None,
                 actor_id: str | None = None) -> PermitCheckDB:
    """Caller authorizes case access and owns commit/rollback. Policy must cover
    the entire version for this case, including all record classifications.
    """
    # The application session disables autoflush. Preserve pending changes before refresh.
    db.flush()
    case = db.get(CaseDB, case_id, with_for_update=True, populate_existing=True)
    if case is None:
        raise LookupError("Case unavailable")
    detection = db.get(DetectionDB, case.detection_id, populate_existing=True,
                       with_for_update={"read": True})
    now = datetime.now(timezone.utc)
    checked = source_id = None
    outcome = _scope(detection)
    if not isinstance(outcome, Result):
        if not version_id:
            outcome = Result("missing_source")
        elif (version_id not in approved_versions() or may_search is None
              or may_search(case_id, version_id) is not True):
            outcome = Result("not_authorized")
        else:
            checked = datetime.now(timezone.utc)
            try:
                with db.begin_nested():
                    source = db.get(PermitSourceVersionDB, version_id, populate_existing=True,
                                    with_for_update={"read": True})
                    if source is None:
                        outcome = Result("missing_source")
                    else:
                        source_id = source.id
                        outcome = _search(db, source, detection, outcome, datetime.now(timezone.utc))
            except DBAPIError as exc:
                # Never continue a broken connection or a transaction needing retry.
                code = getattr(exc.orig, "sqlstate", "") or ""
                if exc.connection_invalidated or code.startswith(("08", "40")) or not db.is_active:
                    raise
                outcome = Result("lookup_failed")
            except ShapelyError:
                outcome = Result("lookup_failed")

    last = db.scalar(select(func.max(PermitCheckDB.attempt_no)).where(
        PermitCheckDB.case_id == case_id))
    check = PermitCheckDB(
        case_id=case_id, attempt_no=(last or 0) + 1, evaluated_at=now,
        checked_at=checked, source_version_id=source_id, record_id=outcome.record_id,
        status=outcome.status, reason=outcome.reason, rule_version="permit-v1",
    )
    db.add(check)
    # Internal event is committed or rolled back with the attempt. No reference,
    # geometry, raw input, source ID or exception text enters its payload.
    db.add(CaseEventDB(
        id=str(uuid4()), case_id=case_id, actor_id=actor_id,
        occurred_at=now, event_type="permit_check", from_status=case.status,
        to_status=case.status, details={
            "attempt": check.attempt_no, "reason": check.reason,
            "status": check.status, "rule": check.rule_version,
            "attempted": checked is not None,
        },
    ))
    db.flush()
    return check
