from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.detection import Forecast
from app.schemas.nbve import (
    ActionId,
    ChangeType,
    OriginCategory,
    PermitStatus,
    Recommendation,
)

CaseStatus = Literal[
    "new",
    "needs_more_information",
    "ready_for_review",
    "in_review",
    "awaiting_verification",
    "confirmed_change",
    "dismissed",
    "closed",
]


class CasePermit(BaseModel):
    status: PermitStatus
    record_ref: str | None = None
    checked_at: datetime | None = None


class NearestAsset(BaseModel):
    id: int
    name: str
    type: str
    criticality: int | None
    distance_m: float
    location: tuple[float, float]


class AssignedReviewer(BaseModel):
    id: str
    name: str | None


class CaseResponse(BaseModel):
    id: str
    detection_id: str
    forecast: Forecast | None = None
    status: CaseStatus
    created_at: datetime
    updated_at: datetime
    origin_category: OriginCategory
    confidence: float | None
    change_type: ChangeType | None
    point: tuple[float, float]
    permit: CasePermit
    nearest_asset: NearestAsset | None
    before_image_id: int
    after_image_id: int
    assigned_reviewer_id: str | None
    assigned_reviewer: AssignedReviewer | None
    assignment_status: Literal["assigned", "unassigned"]
    recommendation: Recommendation


class CasePage(BaseModel):
    items: list[CaseResponse]
    total: int
    limit: int
    offset: int


class HistoryEvent(BaseModel):
    type: Literal[
        "case_created",
        "decision_recorded",
        "recommendation_recomputed",
        "assignment_changed",
    ]
    occurred_at: datetime
    actor_id: str | None
    from_status: CaseStatus | None
    to_status: CaseStatus
    details: dict


class CaseHistory(BaseModel):
    case_id: str
    events: list[HistoryEvent]


class AssignmentRequest(BaseModel):
    # Null removes the current reviewer.
    reviewer_id: str | None


class DecisionRequest(BaseModel):
    decision: Literal["choose_action", "confirm_change", "dismiss"]
    chosen_action: ActionId | None = None
    notes: str | None = Field(default=None, max_length=2000)
