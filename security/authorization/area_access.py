"""Monitoring-area authorization helpers shared by GIS API routes."""

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.area_access import AreaAccessDB
from app.models.user import UserDB
from security.authorization.rbac import Role


def area_ids_for_user(db: Session, user: UserDB):
    """Return a SQL subquery for areas visible to an analyst, or None for admin."""
    if user.role == Role.ADMIN:
        return None
    if user.role == Role.ANALYST:
        return select(AreaAccessDB.monitoring_area_id).where(
            AreaAccessDB.user_id == user.id
        )
    raise HTTPException(status_code=403, detail="Insufficient permissions.")


def require_area_access(db: Session, user: UserDB, area_id: int | None) -> None:
    """Enforce area-level access without revealing whether an unassigned area exists."""
    if user.role == Role.ADMIN:
        return
    if area_id is not None and user.role == Role.ANALYST:
        grant = db.scalar(
            select(AreaAccessDB.user_id).where(
                AreaAccessDB.user_id == user.id,
                AreaAccessDB.monitoring_area_id == area_id,
            )
        )
        if grant is not None:
            return
    raise HTTPException(status_code=404, detail="Resource not found")
