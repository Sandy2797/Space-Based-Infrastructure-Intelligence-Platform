from datetime import datetime, timezone

import pytest

from audit.events import (
    CaseAssignmentChangedEvent,
    LoginFailureEvent,
    LoginSuccessEvent,
    write_case_assignment_changed,
    write_login_failure,
    write_login_success,
)


class MemoryStore:
    def __init__(self):
        self.events = []

    def append(self, event):
        self.events.append(event)


class DatabaseUser:
    def __init__(self, user_id):
        self.id = user_id


def test_login_writers_emit_contract_event_names():
    store = MemoryStore()
    occurred_at = datetime(2026, 12, 19, 12, tzinfo=timezone.utc)

    success = write_login_success(store, actor_id="user-1", occurred_at=occurred_at)
    failure = write_login_failure(store, occurred_at=occurred_at)

    assert success == LoginSuccessEvent("auth.login.success", occurred_at, "user-1")
    assert failure == LoginFailureEvent("auth.login.failure", occurred_at, None)
    assert store.events == [success, failure]


@pytest.mark.parametrize(
    ("previous_reviewer_id", "new_reviewer_id"),
    [("reviewer-1", None), (None, "reviewer-2"), (None, None)],
)
def test_assignment_event_uses_authenticated_user_and_allows_unassigned_reviewers(
    previous_reviewer_id, new_reviewer_id
):
    store = MemoryStore()
    occurred_at = datetime(2026, 12, 19, 12, tzinfo=timezone.utc)

    event = write_case_assignment_changed(
        store,
        authenticated_user=DatabaseUser("admin-from-database"),
        case_id="case-1",
        previous_reviewer_id=previous_reviewer_id,
        new_reviewer_id=new_reviewer_id,
        occurred_at=occurred_at,
    )

    assert event == CaseAssignmentChangedEvent(
        event_type="case.assignment_changed",
        occurred_at=occurred_at,
        case_id="case-1",
        actor_id="admin-from-database",
        previous_reviewer_id=previous_reviewer_id,
        new_reviewer_id=new_reviewer_id,
    )
    assert store.events == [event]


def test_assignment_writer_does_not_accept_actor_id_from_request_data():
    with pytest.raises(TypeError):
        write_case_assignment_changed(
            MemoryStore(),
            authenticated_user=DatabaseUser("admin-from-database"),
            actor_id="forged-request-actor",
            case_id="case-1",
            previous_reviewer_id=None,
            new_reviewer_id="reviewer-1",
        )


def test_writer_rejects_timezone_naive_event_time():
    with pytest.raises(ValueError, match="timezone-aware"):
        write_login_failure(
            MemoryStore(),
            occurred_at=datetime(2026, 12, 19, 12),
        )


def test_storage_errors_are_not_suppressed():
    class FailingStore:
        def append(self, event):
            raise OSError("audit storage unavailable")

    with pytest.raises(OSError, match="audit storage unavailable"):
        write_login_failure(FailingStore())
