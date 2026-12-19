# Authentication integration contract

## Branch and ownership

This implementation is based on `feature/backend-assignment` and is delivered on `feature/seif-authentication`. Shared ORM models and Alembic migrations are unchanged. Backend route protection and inclusion of the auth router remain with the backend owner.

## Endpoints

- `POST /api/v1/auth/login`: accepts `email` and `password`; returns a 15-minute bearer access token and safe user summary.
- `GET /api/v1/auth/me`: returns the currently authenticated user's safe summary.

The router is exported as `app.api.auth.router`. Include it in the FastAPI application with `app.include_router(auth_router)`.

## Dependencies for backend routes

- `get_current_user` from `security.dependencies`: returns the current active `UserDB`; rejects missing/invalid/expired tokens, missing users, and non-active accounts with 401.
- `require_roles(Role.ADMIN)` or `require_roles(Role.REVIEWER)`: FastAPI dependency factory; forbidden current database role returns 403.
- JWT contains only the subject and token metadata. Current role and status are reloaded from the database on every protected request.

Example:

```python
from fastapi import Depends
from app.models.user import UserDB
from security.authorization.rbac import Role
from security.dependencies import get_current_user, require_roles

@router.get("/private")
def private_route(user: UserDB = Depends(get_current_user)):
    return {"user_id": user.id}

@router.patch("/admin-only")
def admin_route(user: UserDB = Depends(require_roles(Role.ADMIN))):
    return {"user_id": user.id}
```

For case authorization, use `can_perform_case_action(role, action, is_assigned=...)` from `security.authorization.case_access`. The assignment flag must be derived from the persisted `CaseDB.assigned_reviewer_id`; do not accept it from request data. For reviewer list endpoints, filter at SQL level. For reviewer case access, return 404 when the case is not assigned to that reviewer. Analysts must receive 403 on decision submission.

## Audit

`AuditEventType.CASE_ASSIGNMENT_CHANGED` is `case.assignment_changed`. Its `AuditEvent` requires `case_id` and `actor_id`, and supports nullable `previous_reviewer_id` and `new_reviewer_id` so assignment and unassignment are both represented. Login success/failure events are emitted through the current logger adapter. Persistent audit storage is intentionally left for the backend-provided adapter.

## Configuration

Set `SECURITY_JWT_SECRET` to a random secret containing at least 32 UTF-8 bytes. Optional `SECURITY_ACCESS_TOKEN_MINUTES` defaults to 15 and is constrained to 1–60. Never commit a real secret. The example placeholder in `.env.example` must be replaced in each deployment environment.

## Dependencies

Install the pinned `argon2-cffi` and `PyJWT` entries in `requirements.txt`.

## Integration ownership

The backend owner should include the auth router, apply `Depends(get_current_user)`/role dependencies to existing endpoints, populate `CaseDecisionDB.reviewer_id` and `CaseEventDB.actor_id` from the authenticated user, and wire the persistent audit adapter once its function signature is confirmed. No shared model or migration change is required by this security branch.
