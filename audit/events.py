"""Typed audit events and the storage boundary used by application routes."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Literal, Optional, Protocol, Union


class AuthenticatedDatabaseUser(Protocol):
    """The authenticated user object supplied by the application's auth layer."""

    id: str


@dataclass(frozen=True)
class LoginSuccessEvent:
    event_type: Literal["auth.login.success"]
    occurred_at: datetime
    actor_id: str


@dataclass(frozen=True)
class LoginFailureEvent:
    event_type: Literal["auth.login.failure"]
    occurred_at: datetime
    actor_id: Optional[str]


@dataclass(frozen=True)
class CaseAssignmentChangedEvent:
    event_type: Literal["case.assignment_changed"]
    occurred_at: datetime
    case_id: str
    actor_id: str
    previous_reviewer_id: Optional[str]
    new_reviewer_id: Optional[str]


AuditEvent = Union[
    LoginSuccessEvent,
    LoginFailureEvent,
    CaseAssignmentChangedEvent,
]


class AuditEventStore(Protocol):
    """Append-only storage interface; a database adapter must implement this."""

    def append(self, event: AuditEvent) -> None:
        """Persist one event, raising an error if it cannot be written."""
        ...


def _event_time(value: Optional[datetime]) -> datetime:
    event_time = value if value is not None else datetime.now(timezone.utc)
    if event_time.tzinfo is None or event_time.utcoffset() is None:
        raise ValueError("occurred_at must be timezone-aware")
    return event_time


def _required_id(value: str, field_name: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty string")
    return value


def _optional_id(value: Optional[str], field_name: str) -> Optional[str]:
    if value is None:
        return None
    return _required_id(value, field_name)


def write_login_success(
    store: AuditEventStore,
    *,
    actor_id: str,
    occurred_at: Optional[datetime] = None,
) -> LoginSuccessEvent:
    event = LoginSuccessEvent(
        event_type="auth.login.success",
        occurred_at=_event_time(occurred_at),
        actor_id=_required_id(actor_id, "actor_id"),
    )
    store.append(event)
    return event


def write_login_failure(
    store: AuditEventStore,
    *,
    actor_id: Optional[str] = None,
    occurred_at: Optional[datetime] = None,
) -> LoginFailureEvent:
    event = LoginFailureEvent(
        event_type="auth.login.failure",
        occurred_at=_event_time(occurred_at),
        actor_id=_optional_id(actor_id, "actor_id"),
    )
    store.append(event)
    return event


def write_case_assignment_changed(
    store: AuditEventStore,
    *,
    authenticated_user: AuthenticatedDatabaseUser,
    case_id: str,
    previous_reviewer_id: Optional[str],
    new_reviewer_id: Optional[str],
    occurred_at: Optional[datetime] = None,
) -> CaseAssignmentChangedEvent:
    """Record an assignment using the actor ID from the trusted auth user."""
    event = CaseAssignmentChangedEvent(
        event_type="case.assignment_changed",
        occurred_at=_event_time(occurred_at),
        case_id=_required_id(case_id, "case_id"),
        actor_id=_required_id(authenticated_user.id, "authenticated_user.id"),
        previous_reviewer_id=_optional_id(
            previous_reviewer_id, "previous_reviewer_id"
        ),
        new_reviewer_id=_optional_id(new_reviewer_id, "new_reviewer_id"),
    )
    store.append(event)
    return event
