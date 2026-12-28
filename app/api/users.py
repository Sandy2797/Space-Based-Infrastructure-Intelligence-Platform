from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.user import UserDB
from app.schemas.user import (
    ReviewerSummary,
    UserDirectoryEntry,
    UserRole,
    UserRoleUpdateRequest,
    UserStatus,
    UserStatusUpdateRequest,
)
from security.audit.events import (
    AuditEvent,
    AuditEventType,
    AuditOutcome,
    emit_audit_event,
)
from security.authorization.rbac import Role
from security.dependencies import require_roles

router = APIRouter(prefix="/api/v1/users", tags=["Users"])


@router.get(
    "",
    response_model=list[ReviewerSummary],
    dependencies=[Depends(require_roles(Role.ADMIN))],
)
def list_reviewers(
    role: Literal["reviewer"],
    db: Session = Depends(get_db),
):
    """Active reviewers who can be assigned to a case. No emails or hashes."""
    return db.scalars(
        select(UserDB)
        .where(UserDB.role == role, UserDB.status == "active")
        .order_by(UserDB.full_name, UserDB.id)
    ).all()


@router.get(
    "/directory",
    response_model=list[UserDirectoryEntry],
)
def list_user_directory(
    role: UserRole | None = None,
    account_status: UserStatus | None = None,
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
    _admin: UserDB = Depends(require_roles(Role.ADMIN)),
):
    """Admin-only account directory. Never returns password hashes or tokens."""
    query = select(UserDB)
    if role is not None:
        query = query.where(UserDB.role == role)
    if account_status is not None:
        query = query.where(UserDB.status == account_status)
    query = query.order_by(UserDB.created_at.desc(), UserDB.id).limit(limit).offset(offset)
    return db.scalars(query).all()


@router.patch(
    "/{user_id}/status",
    response_model=UserDirectoryEntry,
)
def update_user_status(
    user_id: str,
    body: UserStatusUpdateRequest,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_roles(Role.ADMIN)),
) -> UserDirectoryEntry:
    """Suspend, deactivate, reactivate, or activate an account; revoke its sessions."""
    if user_id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Administrators cannot change their own account status.",
        )

    target = db.scalar(select(UserDB).where(UserDB.id == user_id))
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if target.status == body.status:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The account already has the requested status.",
        )

    previous_status = target.status
    result = db.execute(
        update(UserDB)
        .where(
            UserDB.id == target.id,
            UserDB.status == previous_status,
            UserDB.token_version == target.token_version,
        )
        .values(
            status=body.status,
            token_version=UserDB.token_version + 1,
        )
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The account changed concurrently. Refresh and try again.",
        )

    db.commit()
    db.refresh(target)
    emit_audit_event(
        AuditEvent(
            event_type=AuditEventType.ACCOUNT_STATUS_CHANGED,
            outcome=AuditOutcome.SUCCESS,
            actor_id=admin.id,
            target_type="user",
            target_id=target.id,
            status_before=previous_status,
            status_after=body.status,
        )
    )
    return UserDirectoryEntry.model_validate(target)


@router.patch(
    "/{user_id}/role",
    response_model=UserDirectoryEntry,
)
def update_user_role(
    user_id: str,
    body: UserRoleUpdateRequest,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_roles(Role.ADMIN)),
) -> UserDirectoryEntry:
    """Change a user's role and invalidate all previously issued access tokens."""
    if user_id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Administrators cannot change their own role.",
        )

    target = db.scalar(select(UserDB).where(UserDB.id == user_id))
    if target is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    if target.role == body.role:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The account already has the requested role.",
        )

    previous_role = target.role
    result = db.execute(
        update(UserDB)
        .where(
            UserDB.id == target.id,
            UserDB.role == previous_role,
            UserDB.token_version == target.token_version,
        )
        .values(
            role=body.role,
            token_version=UserDB.token_version + 1,
        )
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="The account changed concurrently. Refresh and try again.",
        )

    db.commit()
    db.refresh(target)
    emit_audit_event(
        AuditEvent(
            event_type=AuditEventType.ROLE_CHANGED,
            outcome=AuditOutcome.SUCCESS,
            actor_id=admin.id,
            target_type="user",
            target_id=target.id,
            role_before=previous_role,
            role_after=body.role,
        )
    )
    return UserDirectoryEntry.model_validate(target)
