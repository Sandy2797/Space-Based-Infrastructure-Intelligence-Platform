# RBAC Matrix — Case API v0.2

## Roles

The prototype uses one role per user:

- admin
- analyst
- reviewer

The legacy administrator and manager identifiers are not supported. The authenticated role must come from the authoritative shared User record, not from a client-supplied value or an unverified JWT role claim.

## Case and dashboard action matrix

The following case-action mapping comes from Rana's Case API contract v0.2, which Sandy accepted as the implementation baseline.

| Action | Admin | Analyst | Reviewer |
|---|---:|---:|---:|
| List and view cases | Yes | Yes | Yes (v1: all; v2: assigned only) |
| View image previews and assets | Yes | Yes | Yes (v1: all cases; v2: assigned only) |
| See permit.status | Yes | Yes | Yes (within case scope) |
| See permit.record_ref and permit-record details | Yes | No — return null / omit restricted details | Yes (within case scope) |
| Submit a case decision | Yes | No | Yes (v1: any case; v2: assigned cases only) |
| Recompute a case recommendation | Yes | Yes | No |
| Call POST /nbve/evaluate | Yes | Yes | No |
| View case history | Yes | No | Yes (v1: any case; v2: assigned cases only) |
| Assign a reviewer (later feature) | Yes | No | No |
| Manage users / view security events | Admin only when those endpoints are introduced; not currently in Rana's dashboard | No | No |

### Permit-field separation

Permit status and permit-record details are separate permissions:

- All three roles may see the status label used to explain the recommendation: matched, mismatch, no_record, insufficient_data, or not_applicable when genuinely applicable.
- Analysts must not receive permit.record_ref or permit-record details. The API must return record_ref: null or omit restricted details according to the agreed response schema.
- Admins and reviewers may see permit details only when permitted by the case's object scope.
- Permit authorization is independent of imagery access.

A missing permit record is not evidence of illegality. Use no_record only after a real lookup successfully completes and finds no record. Use insufficient_data when a check cannot be completed or the required information is unavailable. Use not_applicable only when the permit check is genuinely outside the known activity scope.

## Reviewer assignment lifecycle

### v1 — no assignments

- Cases are created automatically and are not owned by a user.
- No reviewer assignment is used.
- Every reviewer may view and decide any case and view its history.
- Each decision must record the authenticated actor and decision timestamp.

### v2 — assignments enabled

- An admin assigns assigned_reviewer_id.
- Reviewers may list, view, preview, decide, view history, and see permit details only for cases assigned to them.
- Admins retain administrative access. Analysts retain the v1 analyst permissions and are not restricted by reviewer assignments.
- An out-of-scope case returns 404 where revealing its existence would disclose protected information.
- Assignment state must be loaded from the trusted database record/query, never supplied by the client.

## Security enforcement rules

- Deny by default; enforce every permission on the backend.
- Frontend hiding or disabling an action is usability only, not authorization.
- Check role permission and object scope separately.
- In reviewer-assignment v2, list queries must enforce assignment filtering in the database query; do not fetch all cases and rely on frontend filtering.
- A missing/invalid/expired access token returns 401. The frontend clears the session and redirects to login.
- An authenticated user lacking permission receives 403. The frontend remains signed in and displays the permission message.
- Unknown or out-of-scope case IDs return 404 where object-existence disclosure is a concern.
- Error bodies use the shared contract: {"detail":"..."}.

## Pure case-policy helper

security/authorization/case_access.py provides database-independent role/action decisions for the v0.2 contract:

- can_perform_case_action(...) returns a boolean and fails closed for unknown roles/actions or invalid scope flags.
- require_case_action(...) raises AuthorizationError when an action is not permitted.
- assignments_enabled=False models v1, where any reviewer may access any case.
- assignments_enabled=True models v2; is_assigned must be derived from the shared database record/query.

This helper is not yet wired into FastAPI routes. It does not query the database, filter list endpoints, redact response fields, or select HTTP status codes. Those remain part of the shared-backend integration.

## Remaining coordination boundary

- The exact shared User field names, status handling, auth endpoints and token lifetime must follow Sandy's finalized integration decision document.
- Sandy owns the shared database models and Alembic migration chain.
- Mohamed and Sandy must finalize audit event visibility, persistence and retention before audit endpoints are enforced.
