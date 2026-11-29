# RBAC Matrix — Draft for Team Review

Roles below are proposed in the individual implementation guide and require team confirmation before enforcement.

| Action | Administrator | Analyst | Reviewer | Manager |
|---|---:|---:|---:|---:|
| View approved imagery | Yes | Yes | Yes | Yes |
| View permit records | Scoped / approved | No by default | Scoped / approved | Scoped / approved |
| Create analysis case | Yes | Yes | No | Yes |
| Submit analysis | Yes | Yes | No | Yes |
| Review case / decision | Yes | No | Yes | Yes |
| Manage users and roles | Yes | No | No | No by default |
| View security/audit events | Yes | No | Scoped review events | Summary only, pending approval |
| Change system security settings | Yes | No | No | No |

## Authorization rules
- Deny by default; grant only explicitly approved actions.
- Enforce permissions on the backend for every request; hiding frontend controls is not authorization.
- Check both role permission and object-level scope/ownership.
- Permit access is independent from imagery access.
- Return 401 for missing/invalid authentication and 403 for authenticated users lacking permission, subject to the agreed API convention.
- Do not expose restricted-record existence when that would leak sensitive information.

## Decisions required
1. Confirm whether Manager exists in the prototype.
2. Define analyst/reviewer access to individual cases and team assignments.
3. Define permit fields visible to each approved role.
4. Define who can view audit events and whether reviewers see only events for assigned cases.
