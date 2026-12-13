from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from shapely.geometry import shape
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.spatial import from_storage
from app.models.case import CaseDB, CaseDecisionDB
from app.models.detection import DetectionDB
from app.schemas.case import (
    CasePage,
    CasePermit,
    CaseResponse,
    CaseStatus,
    DecisionRequest,
)
from app.schemas.nbve import Band, OriginCategory, PermitStatus

# Provisional: no login or role checks until the authentication work is
# integrated.
router = APIRouter(prefix="/api/v1/cases", tags=["Cases"])

DECIDABLE = ("ready_for_review", "in_review", "awaiting_verification")
NEXT_STATUS = {
    "choose_action": "awaiting_verification",
    "confirm_change": "confirmed_change",
    "dismiss": "dismissed",
}


def _as_utc(value: datetime) -> datetime:
    # SQLite may return UTC timestamps without timezone information.
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def to_case_response(case: CaseDB, detection: DetectionDB) -> CaseResponse:
    geometry = shape(from_storage(detection.geometry))
    point = (
        geometry
        if geometry.geom_type == "Point"
        else geometry.representative_point()
    )

    return CaseResponse(
        id=case.id,
        detection_id=case.detection_id,
        status=case.status,
        created_at=_as_utc(case.created_at),
        updated_at=_as_utc(case.updated_at),
        origin_category=detection.origin_category,
        confidence=detection.confidence,
        change_type=detection.change_type,
        point=(point.x, point.y),
        permit=CasePermit(status=case.permit_status),
        nearest_asset=case.nearest_asset,
        before_image_id=detection.before_image_id,
        after_image_id=detection.after_image_id,
        assigned_reviewer_id=case.assigned_reviewer_id,
        recommendation=case.recommendation,
    )


@router.get("", response_model=CasePage)
def list_cases(
    status: CaseStatus | None = None,
    band: Band | None = None,
    origin_category: OriginCategory | None = None,
    permit_status: PermitStatus | None = None,
    q: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    sort: Literal["priority_desc"] = "priority_desc",
    db: Session = Depends(get_db),
):
    filters = []
    if status:
        filters.append(CaseDB.status == status)
    if band:
        filters.append(CaseDB.band == band)
    if origin_category:
        filters.append(DetectionDB.origin_category == origin_category)
    if permit_status:
        filters.append(CaseDB.permit_status == permit_status)
    if q:
        filters.append(CaseDB.id.contains(q.strip().lower(), autoescape=True))

    joined = CaseDB.detection_id == DetectionDB.id
    total = db.scalar(
        select(func.count())
        .select_from(CaseDB)
        .join(DetectionDB, joined)
        .where(*filters)
    )
    rows = db.execute(
        select(CaseDB, DetectionDB)
        .join(DetectionDB, joined)
        .where(*filters)
        .order_by(
            CaseDB.priority_score.is_(None),
            CaseDB.priority_score.desc(),
            CaseDB.created_at.desc(),
            CaseDB.id,
        )
        .limit(limit)
        .offset(offset)
    ).all()

    return CasePage(
        items=[to_case_response(case, detection) for case, detection in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{case_id}", response_model=CaseResponse)
def get_case(case_id: str, db: Session = Depends(get_db)):
    case = db.get(CaseDB, case_id)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")

    return to_case_response(case, db.get(DetectionDB, case.detection_id))


@router.post("/{case_id}/decision", response_model=CaseResponse)
def decide_case(
    case_id: str,
    body: DecisionRequest,
    db: Session = Depends(get_db),
):
    # Lock the row so two decisions cannot both pass the status check.
    case = db.get(CaseDB, case_id, with_for_update=True)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")

    if case.status not in DECIDABLE:
        raise HTTPException(
            status_code=409,
            detail=f"A case with status '{case.status}' cannot be decided",
        )

    chosen_action = None
    if body.decision == "choose_action":
        offered = [
            item["action"]
            for item in case.recommendation.get("ranked_actions", [])
        ]
        if body.chosen_action not in offered:
            raise HTTPException(
                status_code=422,
                detail="chosen_action must be one of the recommended actions",
            )
        chosen_action = body.chosen_action

    new_status = NEXT_STATUS[body.decision]
    now = datetime.now(timezone.utc)

    db.add(
        CaseDecisionDB(
            id=str(uuid4()),
            case_id=case.id,
            decided_at=now,
            decision=body.decision,
            chosen_action=chosen_action,
            notes=body.notes,
            from_status=case.status,
            to_status=new_status,
            recommendation_snapshot=case.recommendation,
        )
    )
    case.status = new_status
    case.updated_at = now
    db.commit()

    return to_case_response(case, db.get(DetectionDB, case.detection_id))
