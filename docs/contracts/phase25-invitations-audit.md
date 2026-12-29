# Phase 25 · Invitations and persistent audit

Integration proposal for Sandy, Seif and Mohamed. The schema reconciliation in this PR adds only the existing pilot asset registry. This document does not enable invitations, send mail or authorize production changes.

## Migration order

1. Shared backend 4b7e495 ends at e7c4a9b21d63 after de91b603ad72. PR #42 adds no revision.
2. Pilot 503ac07 already contains f031be97a2c4 after e7c4a9b21d63. Use that exact revision, registry metadata and Alembic environment. Do not recreate, stamp or renumber it. Never downgrade a populated registry.
3. Once this PR is integrated, synchronize from feature/backend-assignment and check for a single head. Proposed order is Mohamed's audit store first, then Seif's invitation persistence. Mohamed uses f031be97a2c4 only if it is still the verified shared head. Seif uses the actual merged audit head. Do not generate two sibling revisions. If the head moves, Sandy rechecks the chain before another migration is authored.
4. Rehearse on disposable PostGIS from empty, from the prior shared revision and from the pilot revision with existing review history. Verify row counts, metadata drift, new constraints, transaction rollback and a single head. A separate reviewed release is required for any live migration.

## Invitation lifecycle · proposed

Use the existing pilot frontend request shapes under /api/v1. The active administrator comes from the authenticated database user. Never accept an actor or area assignment from the invitation payload.

| Request | Input | Result |
| --- | --- | --- |
| GET /admin/invitations | Admin only | Redacted invitation list with ID, name, email, role, state and expiry. Confirm response envelope with frontend before freezing. |
| POST /admin/invitations | full_name, email, role (analyst or reviewer) | Create pending invitation. Reject an existing account or duplicate active invitation with 409. |
| POST /admin/invitations/{id}/resend | Admin only | Revoke pending version and issue a fresh one atomically. Allow expired invitations to be reissued. |
| DELETE /admin/invitations/{id} | Admin only | Revoke without deleting history. Never disable an accepted account here. |
| POST /auth/accept-invitation | token, password, password_confirmation | Return 204 after committed activation. Require normal sign-in afterwards. |

Persist a unique invitation ID, normalized email, full name, role, unique token digest, issuer ID, UTC issue and expiry times, nullable revocation and redemption timestamps, and optional successor and redeemed user IDs. Store raw tokens only in transient delivery memory. Use the PR #42 invitation primitive. Use an approved HTTPS frontend origin and URL fragment, clear it promptly, and submit the token only in the acceptance body. Use encrypted SMTP. Never return a token in an admin response.

Serialize concurrent operations for the same normalized email. Enforce at most one outstanding unconsumed, unrevoked invitation per email. Retire expired rows before replacement. Lock and recheck validity at redemption. Enforce the existing password policy, hash the password, create one active user with the invited role, mark the invitation used and append the success event in one transaction. Never reactivate an existing user or grant an area implicitly. A delivery failure invalidates only its own version. A stale worker cannot revoke a replacement. Confirm expiry duration, resend limits and delivery retries with Seif.

Use a generic 410 for expired, revoked, invalid or consumed tokens, 422 for invalid fields, 429 for throttling and 503 for unavailable dependencies. Public errors must omit submitted inputs. Admin endpoints require authentication and authorization. Keep the pilot write allowlist unchanged.

## One audit adapter · owner review required

Reuse Mohamed's [PR #20](https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/pull/20) AuditEventStore.append(event) boundary and [issue #9](https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/issues/9). Map security/audit/events.py into that writer. No second audit table or independent success commit.

Approved writer names are auth.login.success, auth.login.failure and case.assignment_changed. Preserve case_id and nullable previous_reviewer_id and new_reviewer_id on assignment. The remaining rows are proposals for Mohamed to approve before implementation.

| Event name | Actor and target |
| --- | --- |
| invitation.created, invitation.resent, invitation.revoked | Authenticated administrator and invitation ID |
| invitation.accepted, invitation.rejected | Newly verified user on acceptance, otherwise unknown unless authenticated. Include only a resolved invitation ID. |
| invitation.delivery_failed | Identified delivery service and exact invitation version |
| auth.password.reset_requested, auth.password.changed | Resolved user when known. Keep public recovery responses generic. |
| authorization.access_denied, evidence.integrity_mismatch | Resolved user or service and opaque resource ID |
| permit_check | Requesting user for manual checks or named service for automated runs, with case ID and attempt number |

Use a unique event_id, event_type, occurred_at in UTC, outcome (success, failure, denied), request_id, target_type, nullable target_id and actor_id, and an allowlisted reason_code. Proposed actor_kind distinguishes user, service and unknown. Service identity needs a separate approved service identifier. Never invent a human actor. Keep event IDs stable on retries and deduplicate at storage. Never include passwords, tokens or their digests, authorization headers, recovery URLs, raw request bodies, email addresses, private file paths, geometry, imagery or permit references.

Successful state changes and required audit appends commit together. Propagate writer failures and roll back changes. Record denials and failed attempts without committing rejected business writes. On audit outage, return a safe error and alert operations without sensitive payloads. Preserve existing case history separately. Enforce append-only writes, restrict audit reads server-side and deny access by default until Mohamed confirms the role matrix, retention, purge authority and failure policy.

## Acceptance before release

- Two simultaneous redemptions create one account and one success event. Expired, revoked and replayed tokens do not mutate users.
- Test resend versus redemption, delayed delivery failure, duplicate normalized email and an existing suspended account.
- Test anonymous and non-admin access, role escalation, area isolation and missing or forged actor IDs.
- Inject a failing writer and check rollback. Verify persistent readback, retry deduplication, redaction and denied update/delete with the runtime database role.
- Use disposable PostGIS, synthetic identities and a fake mail transport. Record the commit, test results, final revision and owner sign-off before enabling routes.
