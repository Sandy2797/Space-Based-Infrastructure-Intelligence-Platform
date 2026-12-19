from enum import Enum

from security.authorization.rbac import Role


class CaseAction(str, Enum):
    VIEW_CASE = "view_case"
    VIEW_IMAGE_PREVIEW = "view_image_preview"
    VIEW_PERMIT_STATUS = "view_permit_status"
    VIEW_PERMIT_DETAILS = "view_permit_details"
    SUBMIT_DECISION = "submit_decision"
    RECOMPUTE_CASE = "recompute_case"
    RUN_NBVE_EVALUATION = "run_nbve_evaluation"
    VIEW_CASE_HISTORY = "view_case_history"
    ASSIGN_REVIEWER = "assign_reviewer"


_ROLE_CASE_ACTIONS = {
    Role.ADMIN: frozenset(CaseAction),
    Role.ANALYST: frozenset({CaseAction.VIEW_CASE, CaseAction.VIEW_IMAGE_PREVIEW, CaseAction.VIEW_PERMIT_STATUS, CaseAction.RECOMPUTE_CASE, CaseAction.RUN_NBVE_EVALUATION}),
    Role.REVIEWER: frozenset({CaseAction.VIEW_CASE, CaseAction.VIEW_IMAGE_PREVIEW, CaseAction.VIEW_PERMIT_STATUS, CaseAction.VIEW_PERMIT_DETAILS, CaseAction.SUBMIT_DECISION, CaseAction.VIEW_CASE_HISTORY}),
}
_REVIEWER_SCOPED_ACTIONS = frozenset({CaseAction.VIEW_CASE, CaseAction.VIEW_IMAGE_PREVIEW, CaseAction.VIEW_PERMIT_STATUS, CaseAction.VIEW_PERMIT_DETAILS, CaseAction.SUBMIT_DECISION, CaseAction.VIEW_CASE_HISTORY})


def can_perform_case_action(role: Role | str, action: CaseAction | str, *, is_assigned: bool = False) -> bool:
    """Check role and v1 assignment scope; is_assigned must come from the database."""
    try:
        normalized_role, normalized_action = Role(role), CaseAction(action)
    except (TypeError, ValueError):
        return False
    if normalized_action not in _ROLE_CASE_ACTIONS[normalized_role]:
        return False
    if normalized_role is Role.REVIEWER and normalized_action in _REVIEWER_SCOPED_ACTIONS and not is_assigned:
        return False
    return True
