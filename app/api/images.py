from datetime import timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.case import CaseDB
from app.models.detection import DetectionDB
from app.models.monitoring_area import MonitoringAreaDB
from app.models.user import UserDB
from security.authorization.rbac import Role
from security.dependencies import get_current_user, require_roles
from app.models.satellite_image import SatelliteImageDB
from app.schemas.satellite_image import (
    SatelliteImageCreate,
    SatelliteImageResponse,
)


from security.authorization.area_access import area_ids_for_user, require_area_access


router = APIRouter(
    prefix="/api/v1/images",
    tags=["Satellite Images"],
)


def require_image_access(db: Session, user: UserDB, record: SatelliteImageDB) -> None:
    if user.role == Role.ADMIN:
        return
    if user.role == Role.ANALYST:
        try:
            require_area_access(db, user, record.monitoring_area_id)
        except HTTPException:
            raise HTTPException(status_code=404, detail="Satellite image not found") from None
        return
    if user.role == Role.REVIEWER:
        assigned_case = db.scalar(
            select(CaseDB.id)
            .join(DetectionDB, CaseDB.detection_id == DetectionDB.id)
            .where(
                CaseDB.assigned_reviewer_id == user.id,
                or_(
                    DetectionDB.before_image_id == record.id,
                    DetectionDB.after_image_id == record.id,
                ),
            )
        )
        if assigned_case is not None:
            return
    raise HTTPException(status_code=404, detail="Satellite image not found")


def to_image_response(
    record: SatelliteImageDB,
) -> SatelliteImageResponse:
    """Convert a database record to an API response."""

    acquired_at = record.acquired_at

    # SQLite may return timestamps without timezone information.
    # Images are stored using UTC, so restore UTC when necessary.
    if acquired_at.tzinfo is None:
        acquired_at = acquired_at.replace(
            tzinfo=timezone.utc
        )

    return SatelliteImageResponse(
        id=record.id,
        monitoring_area_id=record.monitoring_area_id,
        provider=record.provider,
        file_reference=record.file_reference,
        acquired_at=acquired_at,
        crs=record.crs,
        width=record.width,
        height=record.height,
        band_count=record.band_count,
    )


@router.post(
    "",
    response_model=SatelliteImageResponse,
    status_code=201,
)
def register_image(
    image: SatelliteImageCreate,
    db: Session = Depends(get_db),
    _admin: UserDB = Depends(require_roles(Role.ADMIN)),
):
    monitoring_area = db.get(
        MonitoringAreaDB,
        image.monitoring_area_id,
    )

    if monitoring_area is None:
        raise HTTPException(
            status_code=404,
            detail="Monitoring area not found",
        )

    image_data = image.model_dump()

    # Normalize timestamps to UTC before storing them.
    image_data["acquired_at"] = (
        image.acquired_at.astimezone(timezone.utc)
    )

    record = SatelliteImageDB(**image_data)

    db.add(record)
    db.commit()
    db.refresh(record)

    return to_image_response(record)


@router.get(
    "",
    response_model=list[SatelliteImageResponse],
)
def get_images(
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    statement = select(SatelliteImageDB)
    if user.role == Role.ADMIN:
        pass
    elif user.role == Role.ANALYST:
        statement = statement.where(
            SatelliteImageDB.monitoring_area_id.in_(area_ids_for_user(db, user))
        )
    elif user.role == Role.REVIEWER:
        statement = (
            statement
            .join(DetectionDB, or_(
                DetectionDB.before_image_id == SatelliteImageDB.id,
                DetectionDB.after_image_id == SatelliteImageDB.id,
            ))
            .join(CaseDB, CaseDB.detection_id == DetectionDB.id)
            .where(CaseDB.assigned_reviewer_id == user.id)
            .distinct()
        )
    else:
        raise HTTPException(status_code=403, detail="Insufficient permissions.")
    records = db.scalars(statement.order_by(SatelliteImageDB.id)).all()

    return [
        to_image_response(record)
        for record in records
    ]


@router.get(
    "/{image_id}",
    response_model=SatelliteImageResponse,
)
def get_image(
    image_id: int,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    record = db.get(
        SatelliteImageDB,
        image_id,
    )

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Satellite image not found",
        )

    require_image_access(db, user, record)
    return to_image_response(record)
