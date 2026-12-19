import logging

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.user import UserDB
from app.schemas.auth import LoginRequest, TokenResponse, UserSummary
from security.authentication.password import verify_password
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


@router.get("/me", response_model=UserSummary)
def me(current_user: UserDB = Depends(get_current_user)) -> UserSummary:
    return UserSummary.model_validate(current_user)
