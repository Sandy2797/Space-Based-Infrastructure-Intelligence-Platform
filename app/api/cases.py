from datetime import datetime, timezone
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query
from shapely.geometry import shape
from sqlalchemy import case as sql_case, func, select
from sqlalchemy.orm import Session, aliased

from audit.events import write_case_assignment_changed
from app.models.area_access import AreaAccessDB
from app.models.satellite_image import SatelliteImageDB

from app.db.database import get_db
from app.db.spatial import from_storage
from app.models.case import CaseDB, CaseDecisionDB, CaseEventDB
from app.models.detection import DetectionDB
from app.models.permit import PermitCheckDB
from app.models.user import UserDB
from app.schemas.case import (
    AssignedReviewer,
    AssignmentRequest,
    CaseHistory,
    CasePage,
    CasePermit,
    CaseResponse,
    CaseStatus,
    DecisionRequest,
    HistoryEvent,
)
from app.services.case_service import recompute_case
from app.services.permit_policy import (
    historical_details, withheld_expression, withheld_recommendation,
)
from app.schemas.nbve import Band, OriginCategory, PermitStatus

from security.audit.events import (
    AuditEvent, AuditEventType, AuditOutcome, emit_audit_event,
)
from security.authorization.case_access import CaseAction, can_perform_case_action
from security.authorization.rbac import Role
from security.dependencies import get_current_user

router = APIRouter(prefix="/api/v1/cases", tags=["Cases"])

DECIDABLE = ("ready_for_review", "in_review", "awaiting_verification")
FINAL = ("confirmed_change", "dismissed", "closed")
NEXT_STATUS = {
    "choose_action": "awaiting_verification",
    "confirm_change": "confirmed_change",
    "dismiss": "dismissed",
}


def _analyst_detection_ids(user_id: str):
    before = aliased(SatelliteImageDB)
    after = aliased(SatelliteImageDB)
    return (
        select(DetectionDB.id)
        .join(before, before.id == DetectionDB.before_image_id)
        .join(after, after.id == DetectionDB.after_image_id)
        .join(AreaAccessDB, AreaAccessDB.monitoring_area_id == before.monitoring_area_id)
        .where(
            before.monitoring_area_id == after.monitoring_area_id,
            AreaAccessDB.user_id == user_id,
        )
    )


def _case_for_action(
    db: Session, user: UserDB, case_id: str, action: CaseAction, *, lock: bool = False
) -> CaseDB:
    query = select(CaseDB).where(CaseDB.id == case_id)
    if user.role == Role.REVIEWER:
        query = query.where(CaseDB.assigned_reviewer_id == user.id)
    elif user.role == Role.ANALYST:
        query = query.where(CaseDB.detection_id.in_(_analyst_detection_ids(user.id)))
    if lock:
        query = query.with_for_update()
    case = db.scalar(query)
    if case is None:
        raise HTTPException(status_code=404, detail="Case not found")
    if not can_perform_case_action(
        user.role, action, is_assigned=case.assigned_reviewer_id == user.id
    ):
        raise HTTPException(status_code=403, detail="Insufficient permissions.")
    return case


def _as_utc(value: datetime) -> datetime:
    # SQLite may return UTC timestamps without timezone information.
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _latest_checked_at():
    # Select the newest attempt FIRST, even when its timestamp is null.
    # Matching earlier attempts can belong to a superseded recommendation.
    check = PermitCheckDB
    return (
        select(sql_case((check.status == CaseDB.permit_status, check.checked_at)))
        .where(check.case_id == CaseDB.id)
        .order_by(check.attempt_no.desc())
        .limit(1)
        .correlate(CaseDB)
        .scalar_subquery()
    )


def _single_response(db: Session, case: CaseDB, user: UserDB) -> CaseResponse:
    checked, withheld = db.execute(
        select(_latest_checked_at(), withheld_expression())
        .select_from(CaseDB).where(CaseDB.id == case.id)
    ).one()
    return to_case_response(db, case, db.get(DetectionDB, case.detection_id), user, checked, withheld)


def to_case_response(
    db: Session, case: CaseDB, detection: DetectionDB, user: UserDB, checked: datetime | None,
    withheld: bool,
) -> CaseResponse:
    if not can_perform_case_action(
        user.role, CaseAction.VIEW_PERMIT_STATUS, is_assigned=case.assigned_reviewer_id == user.id
    ):
        raise HTTPException(status_code=403, detail="Insufficient permissions.")
    geometry = shape(from_storage(detection.geometry))
    point = (
        geometry
        if geometry.geom_type == "Point"
        else geometry.representative_point()
    )

    reviewer = (
        db.get(UserDB, case.assigned_reviewer_id)
        if case.assigned_reviewer_id
        else None
    )

    return CaseResponse(
        id=case.id,
        detection_id=case.detection_id,
        forecast=detection.forecast,
        status="needs_more_information" if withheld and case.status not in FINAL else case.status,
        created_at=_as_utc(case.created_at),
        updated_at=_as_utc(case.updated_at),
        origin_category=detection.origin_category,
        confidence=detection.confidence,
        change_type=detection.change_type,
        point=(point.x, point.y),
        permit=CasePermit(
            status="insufficient_data" if withheld else case.permit_status,
            checked_at=_as_utc(checked) if checked and not withheld else None,
        ),
        nearest_asset=case.nearest_asset,
        before_image_id=detection.before_image_id,
        after_image_id=detection.after_image_id,
        assigned_reviewer_id=case.assigned_reviewer_id,
        assigned_reviewer=(
            AssignedReviewer(id=reviewer.id, name=reviewer.full_name)
            if reviewer
            else None
        ),
        assignment_status="assigned" if reviewer else "unassigned",
        recommendation=withheld_recommendation(case.recommendation) if withheld else case.recommendation,
    )


@router.get("", response_model=CasePage)
def list_cases(
    status: CaseStatus | None = None,
    band: Band | None = None,
    origin_category: OriginCategory | None = None,
    permit_status: PermitStatus | None = None,
    q: str | None = None,
    assigned_to: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    sort: Literal["priority_desc"] = "priority_desc",
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    withheld = withheld_expression()
    visible_status = sql_case(
        (withheld & CaseDB.status.not_in(FINAL), "needs_more_information"), else_=CaseDB.status)
    visible_permit = sql_case((withheld, "insufficient_data"), else_=CaseDB.permit_status)
    visible_priority = sql_case((~withheld, CaseDB.priority_score))
    filters = []
    # Apply scope to both the count and the page, before optional filters.
    if user.role == Role.REVIEWER:
        filters.append(CaseDB.assigned_reviewer_id == user.id)
    elif user.role == Role.ANALYST:
        filters.append(CaseDB.detection_id.in_(_analyst_detection_ids(user.id)))
    if assigned_to == "me":
        assigned_to = user.id
    if status:
        filters.append(visible_status == status)
    if band:
        filters.append((~withheld) & (CaseDB.band == band))
    if origin_category:
        filters.append(DetectionDB.origin_category == origin_category)
    if permit_status:
        filters.append(visible_permit == permit_status)
    if assigned_to == "unassigned":
        filters.append(CaseDB.assigned_reviewer_id.is_(None))
    elif assigned_to:
        filters.append(CaseDB.assigned_reviewer_id == assigned_to)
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
        select(CaseDB, DetectionDB, _latest_checked_at(), withheld)
        .join(DetectionDB, joined)
        .where(*filters)
        .order_by(
            visible_priority.is_(None),
            visible_priority.desc(),
            CaseDB.created_at.desc(),
            CaseDB.id,
        )
        .limit(limit)
        .offset(offset)
    ).all()

    return CasePage(
        items=[to_case_response(db, case, det, user, checked, hidden)
               for case, det, checked, hidden in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{case_id}", response_model=CaseResponse)
def get_case(
    case_id: str,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    case = _case_for_action(db, user, case_id, CaseAction.VIEW_CASE)

    return _single_response(db, case, user)


@router.post("/{case_id}/decision", response_model=CaseResponse)
def decide_case(
    case_id: str,
    body: DecisionRequest,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    case = _case_for_action(db, user, case_id, CaseAction.SUBMIT_DECISION, lock=True)

    if case.status not in DECIDABLE:
        raise HTTPException(
            status_code=409,
            detail=f"A case with status '{case.status}' cannot be decided",
        )

    if db.scalar(select(withheld_expression()).select_from(CaseDB).where(CaseDB.id == case.id)):
        raise HTTPException(status_code=409, detail="Recompute the case before making a decision.")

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

    decision_id = str(uuid4())
    audit = AuditEvent(
        event_type=AuditEventType.CASE_DECISION_RECORDED,
        occurred_at=now, outcome=AuditOutcome.SUCCESS,
        case_id=case.id, actor_id=user.id,
        target_type="case_decision", target_id=decision_id,
    )
    db.add(
        CaseDecisionDB(
            id=decision_id,
            case_id=case.id,
            reviewer_id=user.id,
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
    # Separate proposed contract. Never submit this to the approved assignment writer.
    if "decision_audit_writer" in db.info:
        db.info["decision_audit_writer"](audit)
    db.commit()
    emit_audit_event(audit)

    return _single_response(db, case, user)


@router.post("/{case_id}/recompute", response_model=CaseResponse)
def recompute(
    case_id: str,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    case = _case_for_action(db, user, case_id, CaseAction.RECOMPUTE_CASE, lock=True)

    if case.status in FINAL:
        raise HTTPException(
            status_code=409,
            detail=f"A case with status '{case.status}' cannot be recomputed",
        )

    recompute_case(db, case, actor_id=user.id)
    db.commit()

    return _single_response(db, case, user)


@router.patch("/{case_id}/assignment", response_model=CaseResponse)
def assign_reviewer(
    case_id: str,
    body: AssignmentRequest,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    case = _case_for_action(db, user, case_id, CaseAction.ASSIGN_REVIEWER, lock=True)

    if body.reviewer_id is not None:
        reviewer = db.get(UserDB, body.reviewer_id)
        if reviewer is None:
            raise HTTPException(status_code=422, detail="Reviewer not found")
        if reviewer.role != "reviewer" or reviewer.status != "active":
            raise HTTPException(
                status_code=422,
                detail="Only an active reviewer can be assigned",
            )

    previous = case.assigned_reviewer_id
    if previous != body.reviewer_id:
        now = datetime.now(timezone.utc)
        db.add(
            CaseEventDB(
                id=str(uuid4()),
                case_id=case.id,
                actor_id=user.id,
                occurred_at=now,
                event_type="assignment_changed",
                from_status=case.status,
                to_status=case.status,
                details={
                    "previous_reviewer_id": previous,
                    "new_reviewer_id": body.reviewer_id,
                },
            )
        )
        audit = AuditEvent(
            event_type=AuditEventType.CASE_ASSIGNMENT_CHANGED,
            occurred_at=now,
            outcome=AuditOutcome.SUCCESS,
            actor_id=user.id,
            case_id=case.id,
            previous_reviewer_id=previous,
            new_reviewer_id=body.reviewer_id,
        )
        if "assignment_audit_store" in db.info:
            write_case_assignment_changed(
                db.info["assignment_audit_store"], authenticated_user=user,
                case_id=case.id, previous_reviewer_id=previous,
                new_reviewer_id=body.reviewer_id, occurred_at=now,
            )
        case.assigned_reviewer_id = body.reviewer_id
        case.updated_at = now
        db.commit()
        emit_audit_event(audit)

    return _single_response(db, case, user)


@router.get("/{case_id}/history", response_model=CaseHistory)
def get_case_history(
    case_id: str,
    db: Session = Depends(get_db),
    user: UserDB = Depends(get_current_user),
):
    case = _case_for_action(db, user, case_id, CaseAction.VIEW_CASE_HISTORY)

    events = [
        HistoryEvent(
            type="decision_recorded",
            occurred_at=_as_utc(item.decided_at),
            actor_id=item.reviewer_id,
            from_status=item.from_status,
            to_status=item.to_status,
            details=historical_details({
                "decision": item.decision,
                "chosen_action": item.chosen_action,
                "notes": item.notes,
                "recommendation": item.recommendation_snapshot,
            }),
        )
        for item in db.scalars(
            select(CaseDecisionDB).where(CaseDecisionDB.case_id == case.id)
        )
    ]
    events += [
        HistoryEvent(
            type=item.event_type,
            occurred_at=_as_utc(item.occurred_at),
            actor_id=item.actor_id,
            from_status=item.from_status,
            to_status=item.to_status,
            details=historical_details(item.details),
        )
        for item in db.scalars(
            select(CaseEventDB).where(
                CaseEventDB.case_id == case.id, CaseEventDB.event_type != "permit_check"
            )
        )
    ]
    events.sort(key=lambda event: event.occurred_at)

    created = HistoryEvent(
        type="case_created",
        occurred_at=_as_utc(case.created_at),
        actor_id=None,
        from_status=None,
        # The first later change shows what the status was at creation.
        to_status=events[0].from_status if events else case.status,
        details={},
    )

    return CaseHistory(case_id=case.id, events=[created, *events])
