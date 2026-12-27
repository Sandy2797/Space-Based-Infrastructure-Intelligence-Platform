import logging
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.user import UserDB
from app.schemas.auth import (
    LoginRequest,
    PasswordResetRequest,
    PasswordResetRequestResponse,
    TokenResponse,
    UserSummary,
)
from security.authentication.password import verify_password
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
    token = create_access_token(user.id, settings.jwt_secret.get_secret_value(), settings.access_token_minutes)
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


@router.get("/me", response_model=UserSummary)
def me(current_user: UserDB = Depends(get_current_user)) -> UserSummary:
    return UserSummary.model_validate(current_user)
