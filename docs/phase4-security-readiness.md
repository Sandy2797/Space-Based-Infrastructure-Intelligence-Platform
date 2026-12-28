# Phase 4 GIS Access Control and Security Readiness

## Implemented in this branch

- All satellite-image catalog routes require a valid active account.
- Image registration is restricted to administrators until a dedicated trusted-ingestion service identity is introduced.
- Administrators can access all image records.
- Analysts can list and retrieve images only in monitoring areas explicitly granted to them.
- Reviewers can retrieve/list image records only when those images are evidence for a case assigned to that reviewer.
- Monitoring-area creation is administrator-only. Analysts can list and retrieve only granted areas.
- Infrastructure-asset creation is administrator-only. Read access is limited to administrators and analysts with an area grant.
- Detection ingestion is administrator-only. Analysts are scoped to granted areas; reviewers are scoped to detections belonging to their assigned cases.
- Revocation is checked against the database on each request, so it takes effect without waiting for access-token expiry.
- Unassigned-area lookups return a non-enumerating 404 for analysts.
- Reusable invitation-token issuance, SHA-256 digesting, and constant-time verification primitives are added; invitation persistence and redemption endpoints remain gated on migration coordination.
- Streaming SHA-256 evidence hashing and verification primitives are added for trusted ingestion; digest persistence and object-version binding remain gated on the shared schema/storage design.

## Role contract

| Resource/action | Admin | Analyst | Reviewer |
|---|---|---|---|
| Create monitoring areas | Yes | No | No |
| Read monitoring areas | All | Granted areas | No direct catalog |
| Register satellite-image metadata | Yes | No | No |
| Read satellite images | All | Granted areas | Assigned-case evidence only |
| Create infrastructure assets | Yes | No | No |
| Read infrastructure assets | All | Granted areas | No direct catalog |
| Ingest detections | Yes | No | No |
| Read detections | All | Granted areas | Assigned cases only |
| Case and permit information | Existing case RBAC | Existing area-scoped case RBAC | Existing assignment-scoped case RBAC |

## Trusted imagery and provenance — remaining integration

The current satellite_images schema stores a storage reference and acquisition metadata but has no content digest, immutable ingestion receipt, or object-version identifier. Do not treat a client-supplied file_reference as proof of image authenticity.

Before production ingestion is enabled, add (after migration coordination):
- SHA-256 digest computed by the trusted ingestion service from the exact stored object bytes.
- Object-storage key and immutable object version/generation; never accept arbitrary public URLs or filesystem paths from clients.
- Acquisition/source metadata, ingestion actor/service identity, ingestion timestamp, and processing lineage.
- A verification operation that re-hashes the retrieved object and fails closed on mismatch.
- Append-only provenance/audit records for registration, replacement, integrity failure, and access-sensitive changes.
- Private object storage, short-lived authorized download URLs, encryption at rest, and least-privilege service credentials.

## Invitations and activation — migration coordination required

Do not create or apply an invitations migration until the backend and audit owners agree on the shared Alembic parent. The intended flow remains:
1. Admin creates an invitation for a normalized email and explicit role.
2. Store only a high-entropy token digest; never store the raw token.
3. Send a single-use, expiring invitation URL through configured SMTP.
4. Create the user as inactive only when the invitation is redeemed, in one transaction.
5. Atomically consume the invitation and create the account; reject replay, expiry, duplicate email, suspended-account conflicts, and role tampering.
6. Emit structured audit events for issue, delivery failure, redemption, expiry, and revocation.
7. Do not reveal whether an email is already registered.

The anonymous detection recommendation preview remains the only public data exception: it computes a recommendation without reading stored case decisions, permit results, or restricted permit references. Reassess this exception before production if detection geometry or nearby-asset context is considered sensitive.

## Permit-data access

Permit references and source records remain internal. Case responses should continue exposing only role-authorized, policy-filtered permit outcomes; restricted source identifiers must not appear in ordinary analyst responses, exports, logs, or frontend payloads. Reviewers receive permit details only through the existing assigned-case action policy. Any new permit endpoint must use the same case authorization decision before querying or serializing restricted records.

## Deployment gates

- Use a retained managed PostgreSQL/PostGIS plan with backups and tested restore procedures; a short-lived free pilot database is not production storage.
- Keep database networking private; do not add broad public IP allowlists.
- Require HTTPS, secure headers, strict CORS origins, and no wildcard credentialed CORS.
- Store JWT, SMTP, database, and object-storage secrets only in the deployment secret manager; rotate any exposed credentials.
- Configure SMTP and verify delivery, bounce/failure handling, and rate limits before enabling recovery/invitations.
- Replace process-local background email delivery with a durable outbox/worker before relying on it for production account workflows.
- Keep health checks non-sensitive and do not expose configuration, secrets, file paths, or database diagnostics.
- Run migration rehearsal and full test/security checks against disposable PostgreSQL/PostGIS before deployment.
- Confirm every GIS/data route is authenticated and scoped; never rely on frontend hiding or CORS as authorization.

## Explicitly not changed here

- No Alembic migration was added or applied.
- No production or shared database was touched.
- No invitation table was added pending migration-parent coordination.
- No persistent audit schema was added; coordinate with the audit owner.
- No real SMTP credentials or production object-storage credentials were configured.