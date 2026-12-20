import json
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, StrictBool
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.models.area_access import AreaAccessDB
from app.models.monitoring_area import MonitoringAreaDB
from app.models.user import UserDB
from security.authorization.rbac import Role
from security.dependencies import require_roles

router = APIRouter(prefix="/api/v1/monitoring-areas", tags=["Monitoring Areas"])
audit = logging.getLogger("security.audit")


class AccessChange(BaseModel):
    model_config = ConfigDict(extra="forbid")
    active: StrictBool


@router.patch("/{area_id}/access/{user_id}")
def change_area_access(
    area_id: int,
    user_id: str,
    body: AccessChange,
    db: Session = Depends(get_db),
    admin: UserDB = Depends(require_roles(Role.ADMIN)),
):
    if db.get(MonitoringAreaDB, area_id) is None:
        raise HTTPException(404, "Monitoring area not found")
    # Serialize changes for this recipient, including a first grant.
    target = db.scalar(select(UserDB).where(UserDB.id == user_id).with_for_update())
    if target is None:
        raise HTTPException(404, "User not found")
    if body.active and (target.role != Role.ANALYST or not target.can_authenticate):
        raise HTTPException(409, "Only active analysts can receive area access")

    row = db.get(AreaAccessDB, (user_id, area_id))
    changed = body.active != (row is not None)
    if changed:
        actor_id = admin.id
        if body.active:
            db.add(AreaAccessDB(user_id=user_id, monitoring_area_id=area_id,
                                granted_by_id=actor_id))
        else:
            db.delete(row)
        db.commit()
        # Transitional structured log only. Persistent audit is a separate integration.
        audit.info(json.dumps({
            "event_type": "area.access_granted" if body.active else "area.access_revoked",
            "occurred_at": datetime.now(timezone.utc).isoformat(),
            "actor_id": actor_id,
            "user_id": user_id,
            "monitoring_area_id": area_id,
        }))
    return {"user_id": user_id, "monitoring_area_id": area_id,
            "active": body.active, "changed": changed}
