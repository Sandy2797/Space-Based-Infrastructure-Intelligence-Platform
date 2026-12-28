# Phase 4 Security Gap Assessment

**Owner:** Seif  
**Assessment date:** 2026-12-28  
**Scope:** Current `feature/backend-assignment` backend plus the open PR #28 head (`64d464a02ca102f46eba9843e485fdae7baa0bc7`).  
**Safety:** This assessment introduces no application code, schema migration, or database change.

## Executive summary

PR #28 is ready for review but remains open and unmerged. It provides the password-reset foundation and token-version session invalidation. The broader Phase 4 account lifecycle and protected-evidence work is not complete. The next implementation must be based on the post-merge shared head and must coordinate schema changes with Mohamed and Sandy.

## Current implementation status

| Area | Observed status | Gap / follow-up |
|---|---|---|
| Login and current-user identity | Implemented in `app/api/auth.py`; active accounts only can authenticate. | Preserve generic credential failures and add tests for every account state. |
| Password reset | Implemented in PR #28: generic request response, throttling, 30-minute one-time hashed tokens, Argon2 update. | Complete integration review and real SMTP test; evaluate durable outbox/worker before production. |
| Access-token invalidation | PR #28 adds `token_version`, JWT `ver`, and database comparison in protected-request authentication. | Verify every account-security mutation increments the version transactionally. |
| Authenticated password change | No dedicated authenticated password-change endpoint was found in the inspected backend auth route. | Add current-password verification, password policy, atomic update, token-version increment, and audit event. |
| Employee invitations / activation | No invitation model or invitation/activation endpoint was found in the inspected backend branch. | Add hashed, expiring, single-use invitation tokens; create the user only during successful activation; enforce role allowlists and admin authorization. |
| Employee directory / account lifecycle | `GET /api/v1/users` currently lists active reviewers for assignment only. | Add a privacy-safe admin directory and controlled suspension/reactivation operations. Never expose password hashes or invitation/reset tokens. |
| Monitoring-area access | Admin-only grant/revoke endpoint and current-grant table exist. | Confirm list/detail/data endpoints enforce grants consistently; suspended users must lose access immediately. |
| Satellite-image API access | The inspected `app/api/images.py` register/list/detail handlers have no authentication or authorization dependencies. | Protect registration and reads; enforce role and monitoring-area grants; avoid exposing raw storage paths; define authorized file delivery separately from metadata. |
| Permit data | Permit source, record, and check models exist. | Review every permit read/write path and response for role restrictions and restricted-reference leakage; keep source approval disabled until explicitly authorized. |
| Audit events | Validated structured audit event definitions exist; area access currently emits transitional structured logs. | Coordinate Mohamed's persistent audit integration; cover invitation, activation, password changes, suspension/reactivation, image access denials, and permit access. |
| Evidence provenance / integrity | Documentation says original imagery must remain unchanged; image API stores a file reference and metadata. Production object storage is not yet agreed in the API docs. | Define trusted storage, content digest (e.g. SHA-256), immutable original handling, provenance metadata, verification behavior, and audit events. Do not treat a path/reference alone as proof of integrity. |

## Security requirements for the next implementation

### Invitation and activation

- Only an administrator may create an invitation.
- Accept only the defined roles: `admin`, `analyst`, and `reviewer`; enforce least privilege and explicit authorization for privileged roles.
- Normalize email addresses and prevent duplicate active users or live invitations.
- Generate high-entropy opaque tokens; store only a cryptographic digest.
- Enforce expiry, single use, revocation/replacement, and atomic consumption.
- Do not create an authenticated user until activation succeeds; create the inactive account and consume the invitation in one transaction, then activate only after required identity/password validation.
- Use generic public responses where account enumeration is possible. Never log raw tokens.
- Rate-limit invitation creation and activation attempts; audit administrator actions and activation outcomes.

### Password change and session lifecycle

- Require an authenticated active user and verify the current password.
- Enforce the shared 16-character minimum password contract.
- Update the Argon2 hash and increment `token_version` in one transaction.
- Decide explicitly whether the current session is also invalidated; document and test the behavior.
- Suspension/reactivation and any credential/role changes that should revoke sessions must increment `token_version` atomically.

### Protected satellite imagery and permits

- Require authentication for image registration and retrieval.
- Apply role checks and monitoring-area authorization on every request, including detail endpoints and any future download/preview endpoint.
- Return non-disclosing not-found responses where resource existence itself is sensitive.
- Never expose filesystem paths, object-store credentials, signed URLs with excessive lifetime, or restricted permit references to unauthorized users.
- Separate metadata authorization from binary object retrieval; use short-lived, scoped download authorization only after access checks.
- Ensure permit checks and source records are accessible only to explicitly authorized roles/services.

## Safe implementation order

1. Complete PR #28 review and merge. Do not change its branch while Sandy reviews it.
2. Re-read the new shared head and confirm the Alembic graph after the merge.
3. Agree with Sandy and Mohamed on migration ownership and ordering before creating or applying any shared migration.
4. Implement authenticated password change and employee invitation/activation with unit, API, abuse-case, and PostgreSQL concurrency tests.
5. Implement admin account directory, suspension/reactivation, and token-version invalidation.
6. Protect image and permit APIs; add authorization matrix tests for admin, analyst, reviewer, inactive, and suspended accounts.
7. Integrate persistent audit events with Mohamed.
8. Agree on object storage and provenance requirements, then implement digest verification and protected file delivery.
9. Run the full test suite, security checks, complete PostgreSQL/PostGIS migration rehearsal, and deployment configuration review.
10. Apply migrations only after explicit team approval and a verified backup/rollback plan.

## Migration and deployment hold

- PR #28's migration is still part of an open feature PR and has not been applied to the shared database.
- Do not create, merge, or apply the next shared migration until the post-PR #28 shared head and Mohamed's audit migration sequence are agreed.
- Do not run migrations against production or the shared database as part of this work.
- SMTP credentials, JWT secrets, object-storage credentials, and production URLs must be supplied through deployment secrets, never committed.

## Verification limits

This assessment is based on the GitHub files inspected on the two stated refs. It is not a substitute for running the repository test suite locally or reviewing every endpoint and test. The new implementation must be validated by CI and a local PostgreSQL/PostGIS rehearsal before it is considered complete.
