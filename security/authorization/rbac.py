from enum import Enum
from types import MappingProxyType
from collections.abc import Collection


class Role(str, Enum):
    ADMIN = "administrator"
    ANALYST = "analyst"
    REVIEWER = "reviewer"
    MANAGER = "manager"


class Permission(str, Enum):
    VIEW_IMAGERY = "view_imagery"
    VIEW_PERMIT_RECORDS = "view_permit_records"
    CREATE_CASE = "create_case"
    SUBMIT_ANALYSIS = "submit_analysis"
    REVIEW_CASE = "review_case"
    MANAGE_USERS = "manage_users"
    VIEW_AUDIT_EVENTS = "view_audit_events"
    VIEW_AUDIT_SUMMARY = "view_audit_summary"
    MANAGE_SECURITY_SETTINGS = "manage_security_settings"


# Draft permission policy based on the team implementation guide.
# Scoped access must still be checked separately.

ROLE_PERMISSIONS = MappingProxyType({
    Role.ADMIN: frozenset(Permission),

    Role.ANALYST: frozenset({
        Permission.VIEW_IMAGERY,
        Permission.CREATE_CASE,
        Permission.SUBMIT_ANALYSIS,
    }),

    Role.REVIEWER: frozenset({
        Permission.VIEW_IMAGERY,
        Permission.VIEW_PERMIT_RECORDS,
        Permission.REVIEW_CASE,
        Permission.VIEW_AUDIT_EVENTS,
    }),

    Role.MANAGER: frozenset({
        Permission.VIEW_IMAGERY,
        Permission.VIEW_PERMIT_RECORDS,
        Permission.CREATE_CASE,
        Permission.SUBMIT_ANALYSIS,
        Permission.REVIEW_CASE,
        Permission.VIEW_AUDIT_SUMMARY,
    }),
})


class AuthorizationError(PermissionError):
    """Raised when a user attempts an unauthorized action."""
    pass


def has_permission(role, permission) -> bool:
    """Check whether a role has a specific permission."""

    try:
        role = Role(role)
        permission = Permission(permission)
    except (ValueError, TypeError):
        return False

    return permission in ROLE_PERMISSIONS.get(role, frozenset())


def require_permission(role, permission) -> None:
    """Reject requests without the required permission."""

    if not has_permission(role, permission):
        raise AuthorizationError(
            f"Role is not authorized to perform: {permission}"
        )


def is_object_in_scope(
    user_id: str,
    authorized_user_ids: Collection[str] | None,
) -> bool:
    """Check whether a user is authorized for a particular object."""

    if not isinstance(user_id, str) or not user_id.strip():
        return False

    if (
        authorized_user_ids is None
        or isinstance(authorized_user_ids, (str, bytes))
    ):
        return False

    return user_id in authorized_user_ids


def require_object_scope(
    user_id: str,
    authorized_user_ids: Collection[str] | None,
) -> None:
    """Reject access outside the user's authorized object scope."""

    if not is_object_in_scope(user_id, authorized_user_ids):
        raise AuthorizationError(
            "User is not authorized to access this resource."
        )


def can_access_permit_record(
    role,
    user_id: str,
    authorized_user_ids: Collection[str] | None,
) -> bool:
    """Require both permit permission and object-level authorization."""

    return (
        has_permission(role, Permission.VIEW_PERMIT_RECORDS)
        and is_object_in_scope(user_id, authorized_user_ids)
    )


def can_access_audit_event(
    role,
    user_id: str,
    authorized_user_ids: Collection[str] | None,
) -> bool:
    """Check permission and scope before viewing an audit event."""

    return (
        has_permission(role, Permission.VIEW_AUDIT_EVENTS)
        and is_object_in_scope(user_id, authorized_user_ids)
    )