import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.user import UserDB
from app.schemas.auth import (
    LoginRequest,
    PasswordResetConfirmRequest,
    PasswordResetConfirmResponse,
    PasswordChangeRequest,
    PasswordChangeResponse,
    PasswordResetRequest,
    PasswordResetRequestResponse,
    TokenResponse,
    UserSummary,
)
from security.authentication.password import hash_password, verify_password
from security.authentication.password_reset import consume_password_reset_token
from security.authentication.password_reset_tasks import process_password_reset_request
from security.authentication.password_reset_rate_limit import record_password_reset_attempt
from security.authentication.token import create_access_token
from security.config import load_security_settings
from security.dependencies import get_current_user
from security.audit.events import AuditEvent, AuditEventType, AuditOutcome, emit_audit_event

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])
logger = logging.getLogger("security.audit")


def _audit_login(event_type: AuditEventType, outcome: AuditOutcome, actor_id: str | None, reason: str | None = None) -> None:
    emit_audit_event(AuditEvent(event_type=event_type, outcome=outcome, actor_id=actor_id, reason_code=reason), logger)


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)) -> TokenResponse:
    email = str(body.email).strip().lower()
    user = db.scalar(select(UserDB).where(UserDB.email == email))
    # Use the same external response for unknown, inactive, suspended, and wrong-password accounts.
    if user is None or not verify_password(body.password, user.hashed_password) or not user.can_authenticate:
        _audit_login(AuditEventType.LOGIN_FAILURE, AuditOutcome.FAILURE, user.id if user else None, "invalid_credentials")
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password.", headers={"WWW-Authenticate": "Bearer"})

    settings = load_security_settings()
    expires_seconds = settings.access_token_minutes * 60
    token = create_access_token(
        user.id,
        settings.jwt_secret.get_secret_value(),
        settings.access_token_minutes,
        token_version=user.token_version,
    )
    _audit_login(AuditEventType.LOGIN_SUCCESS, AuditOutcome.SUCCESS, user.id)
    return TokenResponse(access_token=token, expires_in=expires_seconds, user=UserSummary.model_validate(user))


@router.post(
    "/password-reset/request",
    response_model=PasswordResetRequestResponse,
    status_code=status.HTTP_202_ACCEPTED,
)
def request_password_reset(
    body: PasswordResetRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
) -> PasswordResetRequestResponse:
    """Request a reset link without disclosing whether the account exists."""
    settings = load_security_settings()
    email = str(body.email).strip().lower()
    client_ip = request.client.host if request.client else "unknown"

    allowed = record_password_reset_attempt(
        db,
        secret=settings.jwt_secret.get_secret_value(),
        email=email,
        client_ip=client_ip,
    )
    # Keep the public request path independent of account existence. The
    # account lookup, token creation, and SMTP delivery run after the response.
    db.commit()
    background_tasks.add_task(process_password_reset_request, email, allowed)

    return PasswordResetRequestResponse()


@router.post(
    "/password-reset/confirm",
    response_model=PasswordResetConfirmResponse,
    status_code=status.HTTP_200_OK,
)
def confirm_password_reset(
    body: PasswordResetConfirmRequest,
    db: Session = Depends(get_db),
) -> PasswordResetConfirmResponse:
    """Consume a reset token and atomically change the password and token version."""
    user = consume_password_reset_token(db, body.token)
    if user is None or not user.can_authenticate:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The password reset link is invalid, expired, or already used.",
        )

    new_hash = hash_password(body.new_password)
    result = db.execute(
        update(UserDB)
        .where(UserDB.id == user.id, UserDB.status == "active")
        .values(
            hashed_password=new_hash,
            token_version=UserDB.token_version + 1,
        )
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The password reset link is invalid, expired, or already used.",
        )

    db.commit()
    return PasswordResetConfirmResponse()


@router.post(
    "/password/change",
    response_model=PasswordChangeResponse,
    status_code=status.HTTP_200_OK,
)
def change_password(
    body: PasswordChangeRequest,
    db: Session = Depends(get_db),
    current_user: UserDB = Depends(get_current_user),
) -> PasswordChangeResponse:
    """Change the authenticated user's password and revoke all existing tokens."""
    if not verify_password(body.current_password, current_user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )

    if body.current_password == body.new_password:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="The new password must differ from the current password.",
        )

    result = db.execute(
        update(UserDB)
        .where(
            UserDB.id == current_user.id,
            UserDB.status == "active",
            UserDB.token_version == current_user.token_version,
        )
        .values(
            hashed_password=hash_password(body.new_password),
            token_version=UserDB.token_version + 1,
        )
    )
    if result.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication state changed. Please sign in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    db.commit()
    emit_audit_event(
        AuditEvent(
            event_type=AuditEventType.PASSWORD_CHANGED,
            outcome=AuditOutcome.SUCCESS,
            actor_id=current_user.id,
            target_type="user",
            target_id=current_user.id,
        ),
        logger,
    )
    return PasswordChangeResponse()


@router.get("/me", response_model=UserSummary)
def me(current_user: UserDB = Depends(get_current_user)) -> UserSummary:
    return UserSummary.model_validate(current_user)
