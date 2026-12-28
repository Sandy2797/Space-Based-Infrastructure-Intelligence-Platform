from collections.abc import Callable

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.user import UserDB
from security.authentication.token import decode_access_token
from security.config import load_security_settings
from security.authorization.rbac import Role, normalize_role

_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> UserDB:
    unauthorized = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Invalid or expired authentication credentials.",
        headers={"WWW-Authenticate": "Bearer"},
    )
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise unauthorized
    settings = load_security_settings()
    claims = decode_access_token(credentials.credentials, settings.jwt_secret.get_secret_value())
    if claims is None:
        raise unauthorized
    user = db.scalar(select(UserDB).where(UserDB.id == claims["sub"]))
    if (
        user is None
        or not user.can_authenticate
        or normalize_role(user.role) is None
        or claims["ver"] != user.token_version
    ):
        raise unauthorized
    return user


def require_roles(*roles: Role | str) -> Callable:
    allowed = frozenset(Role(role) for role in roles)
    def role_dependency(user: UserDB = Depends(get_current_user)) -> UserDB:
        # Always use the current database role, never a token role claim.
        if Role(user.role) not in allowed:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions.")
        return user
    return role_dependency


def get_optional_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: Session = Depends(get_db),
) -> UserDB | None:
    if credentials is None:
        return None
    try:
        return get_current_user(credentials=credentials, db=db)
    except HTTPException:
        return None
