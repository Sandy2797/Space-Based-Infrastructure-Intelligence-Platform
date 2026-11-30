# Security Decisions and Team Handover

## Current repository inspection
- Default branch: main.
- At inspection time, the root contains only a minimal README.md and .gitignore.
- No backend framework, database schema, auth implementation, API routes, storage service, or test suite is present.

## Proposed decisions (pending team approval)
- Authentication belongs in the shared backend; do not create a separate auth server.
- Use a maintained Argon2id implementation for password hashing.
- Choose token/session expiry, signing-secret storage, logout/revocation, and HTTPS deployment policy with the backend owner.
- Use server-side RBAC and object-level authorization, deny by default.
- Use SHA-256 for integrity checks; a hash does not prove who supplied a file.
- Preserve uploaded originals unchanged and store derivatives separately with parent references and processing history.

## Handover checklist
### Sandy — backend
- [ ] Backend framework and supported Python version
- [ ] User/identity table and existing auth approach
- [ ] API endpoint inventory and permission integration points
- [ ] Database/storage references and configuration pattern
- [ ] Token/session conventions and error response conventions

### Mohamed — audit
- [ ] Approved security event names and fields
- [ ] Retention expectations and access policy
- [ ] Redaction rules for sensitive values

### Rana — frontend
- [ ] Role-specific screens/actions
- [ ] Expected 401/403 UI states
- [ ] Case ownership/assignment behaviour

### Nada — data/AI
- [ ] Approved data sources and access constraints
- [ ] Image provenance fields
- [ ] Original/derivative relationship and model-output provenance

## Working rules
- Never commit .env, credentials, restricted imagery, real permit records, or large raw datasets.
- Keep mock data clearly labelled.
- Do not silently change shared JSON field names, status values, or coordinate conventions.
- Use pull requests into main; do not commit directly to main.
