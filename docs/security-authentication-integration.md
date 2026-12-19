# Authentication integration contract

## Branch and ownership

This implementation is based on `feature/backend-assignment` and is delivered on `feature/seif-authentication`. Shared ORM models and Alembic migrations are unchanged. The backend integration registers the auth router and protects the case and reviewer-list routes.

## Endpoints

- `POST /api/v1/auth/login`: accepts `email` and `password`; returns a 15-minute bearer access token and safe user summary.
- `GET /api/v1/auth/me`: returns the currently authenticated user's safe summary.

The router is exported as `app.api.auth.router`. The FastAPI application registers it with `app.include_router(auth_router)`.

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

## Case access

| Action | Admin | Analyst | Reviewer |
| --- | --- | --- | --- |
| List and view cases | All | All | Assigned only |
| Recompute | Yes | Yes | No |
| View history and record decisions | Yes | No | Assigned only |
| Change assignment or list reviewers | Yes | No | No |

Missing authentication returns 401. Reviewers receive 404 for a case outside their assignment. A forbidden action on a visible case returns 403. The list applies reviewer scope before counting and pagination. The filter `assigned_to=me` resolves to the authenticated user ID for every role.

The authenticated account supplies the decision reviewer ID and the actor ID for recomputations and assignment changes. The assignment body specifies the target reviewer only. Historical null IDs remain valid. Each changed assignment records `assignment_changed` in case history and emits `case.assignment_changed` through the logger after commit. Repeating the same assignment emits neither event. Persistent audit storage is pending.

Run the default suite with `python -m pytest -q`. The login tests generate their own temporary settings. For the live API configure the signing secret before starting the server. Run PostGIS integration tests separately on the dedicated test database.
