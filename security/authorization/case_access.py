from enum import Enum
from types import MappingProxyType

from security.authorization.rbac import AuthorizationError, Role


class CaseAction(str, Enum):
    """Actions exposed by the v0.2 verification-case contract."""

    VIEW_CASE = "view_case"
    VIEW_IMAGE_PREVIEW = "view_image_preview"
    VIEW_PERMIT_STATUS = "view_permit_status"
    VIEW_PERMIT_DETAILS = "view_permit_details"
    SUBMIT_DECISION = "submit_decision"
    RECOMPUTE_CASE = "recompute_case"
    RUN_NBVE_EVALUATION = "run_nbve_evaluation"
    VIEW_CASE_HISTORY = "view_case_history"
    ASSIGN_REVIEWER = "assign_reviewer"


# Role/action rules are taken from Rana's case API contract v0.2 and
# Sandy's confirmation that v0.2 is the implementation baseline.
# Object assignment is a separate, trusted database-derived condition.
_ROLE_CASE_ACTIONS = MappingProxyType(
    {
        Role.ADMIN: frozenset(CaseAction),
        Role.ANALYST: frozenset(
            {
                CaseAction.VIEW_CASE,
                CaseAction.VIEW_IMAGE_PREVIEW,
                CaseAction.VIEW_PERMIT_STATUS,
                CaseAction.RECOMPUTE_CASE,
                CaseAction.RUN_NBVE_EVALUATION,
            }
        ),
        Role.REVIEWER: frozenset(
            {
                CaseAction.VIEW_CASE,
                CaseAction.VIEW_IMAGE_PREVIEW,
                CaseAction.VIEW_PERMIT_STATUS,
                CaseAction.VIEW_PERMIT_DETAILS,
                CaseAction.SUBMIT_DECISION,
                CaseAction.VIEW_CASE_HISTORY,
            }
        ),
    }
)


_REVIEWER_SCOPED_ACTIONS = frozenset(
    {
        CaseAction.VIEW_CASE,
        CaseAction.VIEW_IMAGE_PREVIEW,
        CaseAction.VIEW_PERMIT_STATUS,
        CaseAction.VIEW_PERMIT_DETAILS,
        CaseAction.SUBMIT_DECISION,
        CaseAction.VIEW_CASE_HISTORY,
    }
)


def can_perform_case_action(
    role: Role | str,
    action: CaseAction | str,
    *,
    assignments_enabled: bool = False,
    is_assigned: bool = False,
) -> bool:
    """Return whether a role may perform an action on a case.

    The is_assigned value must come from the trusted database record/query,
    never from a client-supplied request field. In v1, assignments are
    disabled and all reviewers may access all cases. In v2, reviewer case
    actions require an active assignment. List endpoints must apply the same
    rule in their database query, not just filter results in the frontend.

    This helper checks case-action roles and reviewer assignment only. Before
    returning permit-record fields, the caller must also enforce the separate
    permit-record scope policy (for example, can_access_permit_record) using
    scope information loaded from trusted records. Never use this helper alone
    to disclose permit details.
    """

    if not isinstance(assignments_enabled, bool) or not isinstance(is_assigned, bool):
        return False

    try:
        normalized_role = Role(role)
        normalized_action = CaseAction(action)
    except (TypeError, ValueError):
        return False

    if normalized_action not in _ROLE_CASE_ACTIONS[normalized_role]:
        return False

    if (
        normalized_role is Role.REVIEWER
        and assignments_enabled
        and normalized_action in _REVIEWER_SCOPED_ACTIONS
        and not is_assigned
    ):
        return False

    return True


def require_case_action(
    role: Role | str,
    action: CaseAction | str,
    *,
    assignments_enabled: bool = False,
    is_assigned: bool = False,
) -> None:
    """Raise AuthorizationError when a case action is not permitted."""

    if not can_perform_case_action(
        role,
        action,
        assignments_enabled=assignments_enabled,
        is_assigned=is_assigned,
    ):
        raise AuthorizationError("Role or case scope does not permit this action.")
