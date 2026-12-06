import pytest

from security.authorization.rbac import (
    Role,
    Permission,
    AuthorizationError,
    has_permission,
    require_permission,
    is_object_in_scope,
    require_object_scope,
    can_access_permit_record,
    can_access_audit_event,
)


def test_role_values_match_shared_user_contract():
    assert Role.ADMIN.value == "admin"
    assert Role.ANALYST.value == "analyst"
    assert Role.REVIEWER.value == "reviewer"


def test_admin_has_user_management():
    assert has_permission(
        Role.ADMIN, Permission.MANAGE_USERS
    )


def test_admin_string_role_is_accepted():
    assert has_permission(
        "admin", Permission.MANAGE_USERS
    )


def test_analyst_can_view_imagery():
    assert has_permission(
        Role.ANALYST, Permission.VIEW_IMAGERY
    )


def test_analyst_cannot_view_permits():
    assert not has_permission(
        Role.ANALYST, Permission.VIEW_PERMIT_RECORDS
    )


def test_reviewer_can_review_cases():
    assert has_permission(
        Role.REVIEWER, Permission.REVIEW_CASE
    )


def test_manager_role_is_not_supported():
    assert not has_permission(
        "manager", Permission.VIEW_IMAGERY
    )


def test_legacy_administrator_role_is_not_supported():
    assert not has_permission(
        "administrator", Permission.VIEW_IMAGERY
    )


def test_unknown_role_is_denied():
    assert not has_permission(
        "unknown", Permission.VIEW_IMAGERY
    )


def test_unknown_permission_is_denied():
    assert not has_permission(
        Role.ADMIN, "unknown_permission"
    )


def test_permission_guard_rejects_analyst():
    with pytest.raises(AuthorizationError):
        require_permission(
            Role.ANALYST, Permission.MANAGE_USERS
        )


def test_permission_guard_allows_admin():
    require_permission(
        Role.ADMIN, Permission.MANAGE_USERS
    )


def test_user_within_scope():
    assert is_object_in_scope(
        "user-001",
        ["user-001", "user-002"]
    )


def test_user_outside_scope():
    assert not is_object_in_scope(
        "user-003",
        ["user-001", "user-002"]
    )


def test_empty_scope_denied():
    assert not is_object_in_scope("user-001", [])


def test_scope_guard_rejects_unauthorized_user():
    with pytest.raises(AuthorizationError):
        require_object_scope(
            "user-003",
            ["user-001", "user-002"]
        )


def test_reviewer_can_access_assigned_permit():
    assert can_access_permit_record(
        Role.REVIEWER,
        "user-001",
        ["user-001"]
    )


def test_analyst_cannot_access_permit():
    assert not can_access_permit_record(
        Role.ANALYST,
        "user-001",
        ["user-001"]
    )


def test_reviewer_cannot_access_unassigned_permit():
    assert not can_access_permit_record(
        Role.REVIEWER,
        "user-003",
        ["user-001"]
    )


def test_reviewer_can_access_assigned_audit_event():
    assert can_access_audit_event(
        Role.REVIEWER,
        "user-001",
        ["user-001"]
    )


def test_analyst_cannot_access_audit_events():
    assert not can_access_audit_event(
        Role.ANALYST,
        "user-001",
        ["user-001"]
    )
