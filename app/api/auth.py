import logging
from datetime import datetime, timezone
from hashlib import sha256

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.password_reset import PasswordResetTokenDB
from app.models.user import UserDB
from app.schemas.auth import (
    LoginRequest,
    PasswordResetRequest,
    PasswordResetRequestResponse,
    TokenResponse,
    UserSummary,
)
from security.authentication.password import verify_password
from security.authentication.password_reset import issue_password_reset_token
from security.authentication.password_reset_email import send_password_reset_email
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
    user = db.scalar(select(UserDB).where(UserDB.email == email))
    issued = None
    if allowed and user is not None and user.can_authenticate:
        issued = issue_password_reset_token(db, user.id)

    # Commit rate-limit records and token state before any external SMTP operation.
    db.commit()

    if issued is not None:
        delivered = send_password_reset_email(
            recipient=email,
            token=issued.token,
            settings=settings,
        )
        if not delivered:
            # Revoke only the token from this failed delivery attempt. A newer
            # request may already have issued a different valid token.
            issued_token_hash = sha256(issued.token.encode("ascii")).hexdigest()
            db.execute(
                update(PasswordResetTokenDB)
                .where(
                    PasswordResetTokenDB.user_id == user.id,
                    PasswordResetTokenDB.token_hash == issued_token_hash,
                    PasswordResetTokenDB.used_at.is_(None),
                    PasswordResetTokenDB.revoked_at.is_(None),
                )
                .values(revoked_at=datetime.now(timezone.utc))
            )
            db.commit()

    return PasswordResetRequestResponse()


@router.get("/me", response_model=UserSummary)
def me(current_user: UserDB = Depends(get_current_user)) -> UserSummary:
    return UserSummary.model_validate(current_user)
