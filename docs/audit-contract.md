```markdown
# Audit Event Contract — Proposed

**Status:** Pending review by Mohamed Hany Ibrahim  
**Scope:** Feedback, audit, and evaluation work  
**Purpose:** Agree on the audit contract before integrating the event builder with a shared persistent audit system.

> The event names, fields, and redaction rules below are proposals based on the standalone prototype. They are not approved requirements until confirmed.

## 1. Proposed event names

Use these canonical names:

- `auth.login_success`
- `auth.login_failure`
- `user.permission_changed`
- `integrity.mismatch_detected`
- `image.registered`
- `detection.created`
- `permit.record_accessed`
- `recommendation.created`
- `review.decision_submitted`
- `review.conflict_opened`
- `review.adjudicated`

**Pending confirmation:** Are these names the shared standard? Are other events required?

## 2. Proposed required event fields

Each event contains:

| Field | Proposed meaning |
|---|---|
| `event_id` | Unique event identifier |
| `actor_id` | Authenticated actor’s stable ID; may be absent only when a failed login has no identified actor |
| `action` | Canonical event name from the list above |
| `resource_type` | Type of affected resource |
| `resource_id` | Non-sensitive identifier for the affected resource |
| `timestamp` | Event time in UTC, serialized as ISO 8601 |
| `outcome` | `success`, `failure`, or `denied` |
| `correlation_id` | Request or trace ID used to associate related events |
| `metadata` | Allowlisted, action-specific structured data; empty when none is approved |

**Pending confirmation:** Are these fields mandatory, and should any be added, removed, or nullable?

## 3. Proposed actions to audit

The prototype covers the 11 event types above, including authentication outcomes, permission changes, integrity failures, resource access and creation, and review decisions/adjudication.

**Pending confirmation:** Which actions must emit events? In particular, should denied operations, reads, exports, configuration changes, and administrative actions be included?

## 4. Proposed sensitive-data rules

- Allow metadata only from an approved allowlist for each event type; drop all other fields.
- Never record passwords, tokens, API keys, cookies, session identifiers, private keys, or full free-text comments.
- Record a comment’s length rather than its contents when review auditing requires it.
- Treat pattern-based secret scrubbing as defense in depth; do not rely on it instead of the allowlist.
- Keep actor and resource identifiers to the minimum needed for auditability.

**Pending confirmation:** Are these redaction and data-minimization rules sufficient?

## 5. Proposed storage and persistence

- Write events to the shared persistent audit service, not an in-memory-only store.
- Make the log append-only; enforce protections against updates and deletes in the storage layer.
- Enforce event ID uniqueness and restrict writes and reads to authorized services and users.
- Keep the existing in-memory store for tests or demos only.

**Pending confirmation:** Which service/table owns storage, what database conventions apply, and what should happen if audit persistence is unavailable?

## 6. Retention

**Pending decision:** Set a retention period and identify the owner of that policy. Define any legal-hold or archival requirements and the approved process for eventual deletion or anonymization. Do not assume indefinite retention.

## 7. Who may view audit records

**Pending decision:** Identify the roles allowed to search and view audit records, their permitted scope, and whether access itself must be audited.

**Proposed default for review:** Grant read-only access only to explicitly authorized audit/security roles, following least privilege. Do not grant access to all application users by default.

## Approval checklist

- [ ] Event names and catalogue approved
- [ ] Required fields and nullability approved
- [ ] Required event triggers approved
- [ ] Redaction and metadata allowlists approved
- [ ] Storage and persistence conventions approved
- [ ] Retention period and policy owner specified
- [ ] Viewer roles and access scope approved
- [ ] Audit-service failure behavior specified

Once these decisions are approved, update the prototype to match and integrate it with the shared persistent audit system.
```
