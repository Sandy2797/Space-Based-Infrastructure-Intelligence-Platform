"""Builds NBVE inputs from stored data and creates verification cases."""

from datetime import datetime, timezone
from uuid import uuid4

from pyproj import CRS, Transformer
from shapely import transform as transform_shape
from shapely.geometry import shape
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.spatial import from_storage
from app.models.case import CaseDB, CaseEventDB
from app.models.detection import DetectionDB
from app.models.infrastructure_asset import InfrastructureAssetDB
from app.models.satellite_image import SatelliteImageDB
from app.schemas.nbve import NbveInput, Recommendation
from app.services.nbve import evaluate, get_default_config


def find_priority_asset(
    db: Session,
    detection: DetectionDB,
) -> tuple[InfrastructureAssetDB | None, float | None]:
    """Return the highest-impact asset in the monitoring area and its distance.

    Distance is measured from the footprint, or from the detection geometry
    when there is no footprint.
    """
    before_image = db.get(SatelliteImageDB, detection.before_image_id)
    if before_image is None:
        return None, None

    assets = db.scalars(
        select(InfrastructureAssetDB).where(
            InfrastructureAssetDB.monitoring_area_id
            == before_image.monitoring_area_id
        )
    ).all()
    if not assets:
        return None, None

    footprint = (
        from_storage(detection.footprint)
        if detection.footprint is not None
        else None
    )
    geometry = shape(footprint or from_storage(detection.geometry))
    center = geometry.centroid

    local_crs = CRS.from_proj4(
        f"+proj=aeqd +lat_0={center.y} "
        f"+lon_0={center.x} +datum=WGS84 +units=m +no_defs"
    )
    project = Transformer.from_crs(
        "EPSG:4326", local_crs, always_xy=True
    ).transform
    projected = transform_shape(geometry, project, interleaved=False)

    cfg = get_default_config()
    candidates = []

    for asset in assets:
        projected_asset = transform_shape(
            shape(from_storage(asset.location)), project, interleaved=False
        )
        distance = float(projected.distance(projected_asset))
        proximity = max(
            0.0,
            min(1.0, (cfg.far_m - distance) / (cfg.far_m - cfg.near_m)),
        )
        impact = (asset.criticality or 0) / 5 * proximity

        # Highest impact wins; the closer asset breaks a tie.
        candidates.append((impact, -distance, asset.id, asset))

    _, negative_distance, _, best = max(candidates, key=lambda c: c[:3])
    return best, -negative_distance


def recommend(
    detection: DetectionDB,
    asset: InfrastructureAssetDB | None,
    distance_m: float | None,
) -> Recommendation:
    forecast = detection.forecast or {}

    return evaluate(
        NbveInput(
            confidence=detection.confidence,
            origin_category=detection.origin_category,
            quality_level=detection.quality_level,
            change_type=detection.change_type,
            area_m2=detection.area_m2,
            asset_criticality=asset.criticality if asset else None,
            asset_distance_m=distance_m,
            asset_context_status="available" if asset else "no_assets",
            forecast_risk=forecast.get("risk"),
        )
    )


def _permit_status(detection: DetectionDB, result: Recommendation) -> str:
    if result.status == "ready_for_review":
        return result.permit_status

    # No ranking was produced, and no permit check exists yet.
    if detection.origin_category == "human_made" and detection.change_type in (
        None,
        "construction",
        "demolition",
    ):
        return "insufficient_data"
    return "not_applicable"


def _asset_snapshot(
    asset: InfrastructureAssetDB | None,
    distance_m: float | None,
) -> dict | None:
    if asset is None or distance_m >= get_default_config().far_m:
        return None

    point = shape(from_storage(asset.location)).representative_point()
    return {
        "id": asset.id,
        "name": asset.asset_name,
        "type": asset.asset_type,
        "criticality": asset.criticality,
        "distance_m": round(distance_m, 1),
        "location": [point.x, point.y],
    }


def _case_values(db: Session, detection: DetectionDB) -> dict:
    """The stored fields that come from running the engine."""
    asset, distance_m = find_priority_asset(db, detection)
    result = recommend(detection, asset, distance_m)
    ready = result.status == "ready_for_review"

    return {
        "status": result.status,
        "recommendation": result.model_dump(mode="json"),
        "priority_score": result.priority.score if ready else None,
        "band": result.priority.band if ready else None,
        "permit_status": _permit_status(detection, result),
        "nearest_asset": _asset_snapshot(asset, distance_m),
    }


def create_case(db: Session, detection: DetectionDB) -> CaseDB:
    """Add the case for a detection. The caller commits."""
    case = CaseDB(
        id=str(uuid4()),
        detection_id=detection.id,
        **_case_values(db, detection),
    )
    db.add(case)
    return case


def recompute_case(db: Session, case: CaseDB, *, actor_id: str) -> None:
    """Run the engine again on current data and record it. The caller commits."""
    values = _case_values(db, db.get(DetectionDB, case.detection_id))
    new_status = values.pop("status")

    # A recompute must not undo review progress. The status changes only when
    # the case gains or loses the information needed for a ranking.
    old_status = case.status
    waiting = old_status in ("new", "needs_more_information")
    if new_status == "needs_more_information" or waiting:
        case.status = new_status

    now = datetime.now(timezone.utc)
    db.add(
        CaseEventDB(
            id=str(uuid4()),
            case_id=case.id,
            actor_id=actor_id,
            occurred_at=now,
            event_type="recommendation_recomputed",
            from_status=old_status,
            to_status=case.status,
            details={
                "previous_recommendation": case.recommendation,
                "recommendation": values["recommendation"],
            },
        )
    )
    for name, value in values.items():
        setattr(case, name, value)
    case.updated_at = now
