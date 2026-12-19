# Audit event contract

**Status:** Approved for the events and fields below.

**Scope:** Authentication login outcomes and case-assignment changes.

## Common fields and event names

Every event has `event_type` and timezone-aware `occurred_at`. The supported
event names are:

- `auth.login.success`
- `auth.login.failure`
- `case.assignment_changed`

Login events include `actor_id`; it is required for a successful login and may
be null for a failed attempt when no database user could be identified.

`case.assignment_changed` includes:

| Field | Meaning |
|---|---|
| `case_id` | Case whose reviewer assignment changed |
| `actor_id` | ID from the authenticated admin's database user object |
| `previous_reviewer_id` | Previous reviewer, or null if unassigned |
| `new_reviewer_id` | New reviewer, or null if the assignment was removed |

The case writer accepts `authenticated_user`, not a caller-provided `actor_id`.
Routes must pass the authenticated database user supplied by the trusted
authentication layer; they must not copy an actor ID from request data.

## Module and route integration contract

The writer is in `audit/events.py`. A route passes the authenticated admin
object supplied by its authentication dependency:

```python
from audit.events import write_case_assignment_changed

event = write_case_assignment_changed(
    store,
    authenticated_user=authenticated_admin,
    case_id=case_id,
    previous_reviewer_id=previous_reviewer_id,
    new_reviewer_id=new_reviewer_id,
)
```

Function signature:

```text
write_case_assignment_changed(
    store: AuditEventStore,
    *,
    authenticated_user: AuthenticatedDatabaseUser,
    case_id: str,
    previous_reviewer_id: Optional[str],
    new_reviewer_id: Optional[str],
    occurred_at: Optional[datetime] = None,
) -> CaseAssignmentChangedEvent
```

Authentication routes can call `write_login_success(store, *, actor_id: str,
occurred_at: Optional[datetime] = None)` after resolving the database user, or
`write_login_failure(store, *, actor_id: Optional[str] = None,
occurred_at: Optional[datetime] = None)` when recording a failed attempt.

`AuditEventStore.append(event)` is the storage boundary. The writer validates
the event data and propagates storage errors; it does not swallow failed audit
writes. No application routes, database adapter, or persistent audit storage
are present in this repository yet. The included test store is in-memory only.
Application integration must supply an adapter whose `append` implementation
persists the immutable event records.
