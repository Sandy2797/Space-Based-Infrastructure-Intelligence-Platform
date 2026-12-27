from datetime import datetime, timezone

import pytest

from security.authentication.password import hash_password, verify_password
from security.authentication.token import create_access_token, decode_access_token
from security.audit.events import AuditEvent, AuditEventType, AuditOutcome
from security.authorization.case_access import CaseAction, can_perform_case_action
from security.authorization.rbac import Role

SECRET = "test-only-secret-with-at-least-32-bytes-long"


def test_password_hash_verifies_and_is_not_plaintext():
    encoded = hash_password("correct horse battery staple")
    assert encoded != "correct horse battery staple"
    assert verify_password("correct horse battery staple", encoded)
    assert not verify_password("wrong password", encoded)


def test_access_token_round_trip_contains_subject_version_not_role():
    token = create_access_token("user-123", SECRET, 15, token_version=7)
    claims = decode_access_token(token, SECRET)
    assert claims is not None
    assert claims["sub"] == "user-123"
    assert claims["ver"] == 7
    assert "role" not in claims


def test_expired_or_tampered_token_is_rejected():
    token = create_access_token("user-123", SECRET, 15) + "tampered"
    assert decode_access_token(token, SECRET) is None


def test_token_rejects_short_secret():
    with pytest.raises(ValueError):
        create_access_token("user-123", "too-short")


def test_token_rejects_negative_or_boolean_version():
    with pytest.raises(ValueError):
        create_access_token("user-123", SECRET, token_version=-1)
    with pytest.raises(ValueError):
        create_access_token("user-123", SECRET, token_version=True)


def test_reviewer_case_access_requires_database_assignment():
    assert can_perform_case_action(Role.REVIEWER, CaseAction.VIEW_CASE, is_assigned=True)
    assert not can_perform_case_action(Role.REVIEWER, CaseAction.VIEW_CASE, is_assigned=False)
    assert can_perform_case_action(Role.ANALYST, CaseAction.RECOMPUTE_CASE)
    assert not can_perform_case_action(Role.ANALYST, CaseAction.SUBMIT_DECISION)


def test_case_assignment_audit_event_supports_assignment_and_unassignment():
    assigned = AuditEvent(
        event_type=AuditEventType.CASE_ASSIGNMENT_CHANGED,
        outcome=AuditOutcome.SUCCESS,
        occurred_at=datetime.now(timezone.utc),
        case_id="case-1",
        actor_id="admin-1",
        previous_reviewer_id=None,
        new_reviewer_id="reviewer-1",
    )
    unassigned = AuditEvent(
        event_type=AuditEventType.CASE_ASSIGNMENT_CHANGED,
        outcome=AuditOutcome.SUCCESS,
        case_id="case-1",
        actor_id="admin-1",
        previous_reviewer_id="reviewer-1",
        new_reviewer_id=None,
    )
    assert assigned.event_type.value == "case.assignment_changed"
    assert unassigned.new_reviewer_id is None


def test_case_assignment_audit_requires_case_and_actor():
    with pytest.raises(ValueError):
        AuditEvent(
            event_type=AuditEventType.CASE_ASSIGNMENT_CHANGED,
            outcome=AuditOutcome.SUCCESS,
        )
