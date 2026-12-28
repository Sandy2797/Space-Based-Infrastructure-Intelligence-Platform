
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.spatial import (
    STORAGE_CRS,
    from_storage,
    to_storage,
)
from app.db.database import get_db
from app.models.monitoring_area import MonitoringAreaDB
from app.models.user import UserDB
from security.authorization.rbac import Role
from security.authorization.area_access import area_ids_for_user, require_area_access
from security.dependencies import get_current_user, require_roles
from app.schemas.monitoring_area import (
    MonitoringAreaCreate,
    MonitoringAreaResponse,
)


router = APIRouter(
    prefix="/api/v1/monitoring-areas",
    tags=["Monitoring Areas"],
)


def to_area_response(
    record: MonitoringAreaDB,
) -> MonitoringAreaResponse:
    return MonitoringAreaResponse(
        id=record.id,
        name=record.name,
        crs=record.crs,
        geometry_crs=STORAGE_CRS,
        geometry=from_storage(record.geometry),
    )


@router.post(
    "",
    response_model=MonitoringAreaResponse,
    status_code=201,
)
def create_monitoring_area(
    area: MonitoringAreaCreate,
    db: Session = Depends(get_db),
    _admin: UserDB = Depends(require_roles(Role.ADMIN)),
):
    try:
        stored_geometry = to_storage(
            area.geometry,
            db,
            source_crs=area.crs,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail=str(exc),
        ) from exc

    record = MonitoringAreaDB(
        name=area.name,
        crs=area.crs,
        geometry=stored_geometry,
    )

    db.add(record)
    db.commit()
    db.refresh(record)

    return to_area_response(record)


@router.get(
    "",
    response_model=list[MonitoringAreaResponse],
)
def get_monitoring_areas(
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    statement = select(MonitoringAreaDB)
    if user.role == Role.ADMIN:
        pass
    elif user.role == Role.ANALYST:
        statement = statement.where(MonitoringAreaDB.id.in_(area_ids_for_user(db, user)))
    else:
        raise HTTPException(status_code=403, detail="Insufficient permissions.")
    records = db.scalars(statement.order_by(MonitoringAreaDB.id)).all()

    return [
        to_area_response(record)
        for record in records
    ]


@router.get(
    "/{area_id}",
    response_model=MonitoringAreaResponse,
)
def get_monitoring_area(
    area_id: int,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    try:
        require_area_access(db, user, area_id)
    except HTTPException:
        raise HTTPException(status_code=404, detail="Monitoring area not found") from None

    record = db.get(
        MonitoringAreaDB,
        area_id,
    )

    if record is None:
        raise HTTPException(
            status_code=404,
            detail="Monitoring area not found",
        )

    return to_area_response(record)
