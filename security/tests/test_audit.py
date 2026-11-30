
import json
import logging

import pytest

from datetime import datetime
from pydantic import ValidationError

from security.audit.events import (
    AuditEvent,
    AuditEventType,
    AuditOutcome,
    emit_audit_event,
)


def test_create_login_success_event():
    event = AuditEvent(
        event_type=AuditEventType.LOGIN_SUCCESS,
        outcome=AuditOutcome.SUCCESS,
        actor_id="user-001",
    )

    assert event.event_type == AuditEventType.LOGIN_SUCCESS
    assert event.actor_id == "user-001"


def test_create_login_failure_event():
    event = AuditEvent(
        event_type=AuditEventType.LOGIN_FAILURE,
        outcome=AuditOutcome.FAILURE,
        reason_code="invalid_credentials",
    )

    assert event.outcome == AuditOutcome.FAILURE


def test_create_access_denied_event():
    event = AuditEvent(
        event_type=AuditEventType.ACCESS_DENIED,
        outcome=AuditOutcome.DENIED,
        actor_id="user-001",
        reason_code="insufficient_permissions",
    )

    assert event.actor_id == "user-001"


def test_integrity_mismatch_requires_file_id():
    with pytest.raises(ValidationError):
        AuditEvent(
            event_type=AuditEventType.INTEGRITY_MISMATCH,
            outcome=AuditOutcome.FAILURE,
        )


def test_integrity_mismatch_with_file_id():
    event = AuditEvent(
        event_type=AuditEventType.INTEGRITY_MISMATCH,
        outcome=AuditOutcome.FAILURE,
        file_id="evidence-001",
    )

    assert event.file_id == "evidence-001"


def test_role_change_requires_both_roles():
    with pytest.raises(ValidationError):
        AuditEvent(
            event_type=AuditEventType.ROLE_CHANGED,
            outcome=AuditOutcome.SUCCESS,
            target_id="user-002",
            role_before="analyst",
        )


def test_role_change_with_complete_information():
    event = AuditEvent(
        event_type=AuditEventType.ROLE_CHANGED,
        outcome=AuditOutcome.SUCCESS,
        actor_id="admin-001",
        target_id="user-002",
        role_before="analyst",
        role_after="reviewer",
    )

    assert event.role_before == "analyst"
    assert event.role_after == "reviewer"


def test_sensitive_password_field_rejected():
    with pytest.raises(ValidationError):
        AuditEvent(
            event_type=AuditEventType.LOGIN_SUCCESS,
            outcome=AuditOutcome.SUCCESS,
            actor_id="user-001",
            password="SecretPassword123",
        )


def test_unexpected_metadata_rejected():
    with pytest.raises(ValidationError):
        AuditEvent(
            event_type=AuditEventType.LOGIN_SUCCESS,
            outcome=AuditOutcome.SUCCESS,
            extra_information="sensitive data",
        )


def test_newline_in_identifier_rejected():
    with pytest.raises(ValidationError):
        AuditEvent(
            event_type=AuditEventType.LOGIN_SUCCESS,
            outcome=AuditOutcome.SUCCESS,
            actor_id="user-001\nINJECTED LOG",
        )


def test_naive_timestamp_rejected():
    with pytest.raises(ValidationError):
        AuditEvent(
            event_type=AuditEventType.LOGIN_SUCCESS,
            outcome=AuditOutcome.SUCCESS,
            occurred_at=datetime(2026, 11, 30),
        )


def test_event_emitted_as_json(caplog):
    logger = logging.getLogger("security.audit.test")

    event = AuditEvent(
        event_type=AuditEventType.LOGIN_SUCCESS,
        outcome=AuditOutcome.SUCCESS,
        actor_id="user-001",
    )

    with caplog.at_level(logging.INFO, logger="security.audit.test"):
        emit_audit_event(event, logger)

    assert len(caplog.records) == 1

    record = json.loads(caplog.records[0].message)

    assert record["event_type"] == "auth.login.success"
    assert record["actor_id"] == "user-001"
    assert "event_id" in record
    assert "occurred_at" in record
