# RBAC Matrix - Initial Integration Draft

## Approved role identifiers

Sandy confirmed the initial User role identifiers on 6 December 2026:

- admin
- analyst
- reviewer

The previously proposed Manager role is not part of the initial prototype.
The previous "administrator" identifier is replaced by "admin".

## Proposed Permission Matrix

The role names are confirmed. The permission assignments below preserve
the existing security design proposal and still require team confirmation
before enforcement on production API routes.

| Action | Admin | Analyst | Reviewer |
|---|---:|---:|---:|
| View approved imagery | Yes | Yes | Yes |
| View permit records | Scoped / approved | No | Scoped / approved |
| Create analysis case | Yes | Yes | No |
| Submit analysis | Yes | Yes | No |
| Review case / decision | Yes | No | Yes |
| Manage users and roles | Yes | No | No |
| View security/audit events | Yes | No | Scoped review events |
| Change system security settings | Yes | No | No |

## Authorization Rules

- Deny by default; grant only explicitly approved actions.
- Enforce permissions on the backend for every request.
- Check both role permission and object-level scope/ownership.
- Permit access is independent from imagery access.
- Return 401 for missing/invalid authentication and 403 for authenticated
  users lacking permission, subject to the agreed API convention.
- Do not expose restricted-record existence when that would leak sensitive
  information.
- Inactive users must not authenticate or access protected endpoints.
- The authenticated user's role must come from the authoritative User
  record, not an unverified client-supplied value.

## Decisions Still Required

1. Define analyst and reviewer access to individual cases and team assignments.
2. Define which permit fields are visible to each approved role.
3. Define whether reviewers can see only audit events for assigned cases.
4. Confirm the proposed permission assignments with Sandy and the relevant
   workstream owners before route-level enforcement.
