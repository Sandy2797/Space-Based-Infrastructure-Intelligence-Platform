import logging
import re
from datetime import datetime, timedelta, timezone
from enum import Enum
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class AuditEventType(str, Enum):
    LOGIN_SUCCESS = "auth.login.success"
    LOGIN_FAILURE = "auth.login.failure"
    PASSWORD_CHANGED = "auth.password.changed"
    ACCOUNT_STATUS_CHANGED = "user.account_status_changed"
    ACCESS_DENIED = "authorization.access_denied"
    ROLE_CHANGED = "user.role_changed"
    UPLOAD_REJECTED = "file.upload_rejected"
    INTEGRITY_MISMATCH = "evidence.integrity_mismatch"
    CASE_DECISION_RECORDED = "case.decision_recorded"
    CASE_ASSIGNMENT_CHANGED = "case.assignment_changed"


class AuditOutcome(str, Enum):
    SUCCESS = "success"
    FAILURE = "failure"
    DENIED = "denied"


class AuditEvent(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    event_id: UUID = Field(default_factory=uuid4)
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    event_type: AuditEventType
    outcome: AuditOutcome
    actor_id: str | None = None
    target_type: str | None = None
    target_id: str | None = None
    request_id: str | None = None
    reason_code: str | None = None
    role_before: str | None = None
    role_after: str | None = None
    status_before: str | None = None
    status_after: str | None = None
    file_id: str | None = None
    case_id: str | None = None
    previous_reviewer_id: str | None = None
    new_reviewer_id: str | None = None

    @field_validator("occurred_at")
    @classmethod
    def validate_timestamp(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() != timedelta(0):
            raise ValueError("Audit timestamps must use UTC.")
        return value

    @field_validator(
        "actor_id", "target_type", "target_id", "request_id", "reason_code",
        "role_before", "role_after", "status_before", "status_after", "file_id", "case_id",
        "previous_reviewer_id", "new_reviewer_id",
    )
    @classmethod
    def validate_safe_strings(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value or not value.isascii() or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}", value):
            raise ValueError("Invalid audit identifier.")
        return value

    @model_validator(mode="after")
    def validate_event_fields(self):
        if self.event_type == AuditEventType.INTEGRITY_MISMATCH and not self.file_id:
            raise ValueError("Integrity mismatch requires a file identifier.")
        if self.event_type == AuditEventType.ACCOUNT_STATUS_CHANGED:
            if not self.target_id or not self.status_before or not self.status_after:
                raise ValueError("Account status change requires target ID and previous/new statuses.")
        if self.event_type == AuditEventType.ROLE_CHANGED:
            if not self.target_id or not self.role_before or not self.role_after:
                raise ValueError("Role change requires target ID and previous/new roles.")
        if self.event_type == AuditEventType.CASE_DECISION_RECORDED:
            if not self.case_id or not self.actor_id or not self.target_id:
                raise ValueError("A decision requires case, actor and decision IDs.")
        if self.event_type == AuditEventType.CASE_ASSIGNMENT_CHANGED:
            if not self.case_id or not self.actor_id:
                raise ValueError("Case assignment change requires case_id and actor_id.")
            if self.previous_reviewer_id == self.new_reviewer_id:
                raise ValueError("Assignment change must change the reviewer assignment.")
        return self


def emit_audit_event(event: AuditEvent, logger: logging.Logger | None = None) -> None:
    """Emit a validated event as structured JSON; persistence is supplied by the backend integration."""
    if not isinstance(event, AuditEvent):
        raise TypeError("A validated AuditEvent is required.")
    (logger or logging.getLogger("security.audit")).info(event.model_dump_json())
