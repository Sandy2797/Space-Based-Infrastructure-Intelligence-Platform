from typing import Literal

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.user import UserDB
from app.schemas.user import ReviewerSummary

from security.authorization.rbac import Role
from security.dependencies import require_roles

router = APIRouter(prefix="/api/v1/users", tags=["Users"])


@router.get(
    "", response_model=list[ReviewerSummary],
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
