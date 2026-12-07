import pytest

from security.authorization.rbac import AuthorizationError, Role
from security.authorization.case_access import (
    CaseAction,
    can_perform_case_action,
    require_case_action,
)


@pytest.mark.parametrize("role", [Role.ADMIN, Role.ANALYST, Role.REVIEWER])
def test_all_roles_can_view_cases_and_image_previews_in_v1(role):
    assert can_perform_case_action(role, CaseAction.VIEW_CASE)
    assert can_perform_case_action(role, CaseAction.VIEW_IMAGE_PREVIEW)
    assert can_perform_case_action(role, CaseAction.VIEW_PERMIT_STATUS)


def test_analyst_sees_permit_status_but_not_permit_details():
    assert can_perform_case_action(Role.ANALYST, CaseAction.VIEW_PERMIT_STATUS)
    assert not can_perform_case_action(
        Role.ANALYST, CaseAction.VIEW_PERMIT_DETAILS
    )


def test_admin_and_reviewer_can_view_permit_details_in_v1():
    assert can_perform_case_action(Role.ADMIN, CaseAction.VIEW_PERMIT_DETAILS)
    assert can_perform_case_action(Role.REVIEWER, CaseAction.VIEW_PERMIT_DETAILS)


def test_reviewer_and_admin_can_submit_decisions():
    assert can_perform_case_action(Role.ADMIN, CaseAction.SUBMIT_DECISION)
    assert can_perform_case_action(Role.REVIEWER, CaseAction.SUBMIT_DECISION)
    assert not can_perform_case_action(Role.ANALYST, CaseAction.SUBMIT_DECISION)


def test_analyst_and_admin_can_recompute_and_run_nbve():
    for role in (Role.ADMIN, Role.ANALYST):
        assert can_perform_case_action(role, CaseAction.RECOMPUTE_CASE)
        assert can_perform_case_action(role, CaseAction.RUN_NBVE_EVALUATION)
    assert not can_perform_case_action(
        Role.REVIEWER, CaseAction.RECOMPUTE_CASE
    )
    assert not can_perform_case_action(
        Role.REVIEWER, CaseAction.RUN_NBVE_EVALUATION
    )


def test_history_is_admin_or_reviewer_only_in_v1():
    assert can_perform_case_action(Role.ADMIN, CaseAction.VIEW_CASE_HISTORY)
    assert can_perform_case_action(Role.REVIEWER, CaseAction.VIEW_CASE_HISTORY)
    assert not can_perform_case_action(Role.ANALYST, CaseAction.VIEW_CASE_HISTORY)


def test_only_admin_can_assign_reviewers():
    assert can_perform_case_action(Role.ADMIN, CaseAction.ASSIGN_REVIEWER)
    assert not can_perform_case_action(Role.ANALYST, CaseAction.ASSIGN_REVIEWER)
    assert not can_perform_case_action(Role.REVIEWER, CaseAction.ASSIGN_REVIEWER)


def test_reviewer_has_all_case_access_in_v1_without_assignments():
    for action in (
        CaseAction.VIEW_CASE,
        CaseAction.VIEW_IMAGE_PREVIEW,
        CaseAction.VIEW_PERMIT_STATUS,
        CaseAction.VIEW_PERMIT_DETAILS,
        CaseAction.SUBMIT_DECISION,
        CaseAction.VIEW_CASE_HISTORY,
    ):
        assert can_perform_case_action(
            Role.REVIEWER,
            action,
            assignments_enabled=False,
            is_assigned=False,
        )


def test_reviewer_is_limited_to_assigned_cases_in_v2():
    scoped_actions = (
        CaseAction.VIEW_CASE,
        CaseAction.VIEW_IMAGE_PREVIEW,
        CaseAction.VIEW_PERMIT_STATUS,
        CaseAction.VIEW_PERMIT_DETAILS,
        CaseAction.SUBMIT_DECISION,
        CaseAction.VIEW_CASE_HISTORY,
    )
    for action in scoped_actions:
        assert not can_perform_case_action(
            Role.REVIEWER,
            action,
            assignments_enabled=True,
            is_assigned=False,
        )
        assert can_perform_case_action(
            Role.REVIEWER,
            action,
            assignments_enabled=True,
            is_assigned=True,
        )


def test_admin_is_not_limited_by_reviewer_assignments():
    assert can_perform_case_action(
        Role.ADMIN,
        CaseAction.VIEW_CASE,
        assignments_enabled=True,
        is_assigned=False,
    )


def test_analyst_is_not_limited_by_reviewer_assignments():
    assert can_perform_case_action(
        Role.ANALYST,
        CaseAction.VIEW_CASE,
        assignments_enabled=True,
        is_assigned=False,
    )


@pytest.mark.parametrize(
    "role,action",
    [("unknown", CaseAction.VIEW_CASE), (Role.ADMIN, "unknown_action")],
)
def test_unknown_role_or_action_fails_closed(role, action):
    assert not can_perform_case_action(role, action)


def test_non_boolean_scope_flags_fail_closed():
    assert not can_perform_case_action(
        Role.REVIEWER,
        CaseAction.VIEW_CASE,
        assignments_enabled="true",
    )


def test_guard_raises_for_analyst_decision():
    with pytest.raises(AuthorizationError):
        require_case_action(Role.ANALYST, CaseAction.SUBMIT_DECISION)
