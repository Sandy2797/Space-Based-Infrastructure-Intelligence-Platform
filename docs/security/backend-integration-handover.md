# Backend Integration Handover — Trusted Data & Access Control

**Project:** Space-Based Infrastructure Intelligence Platform
**Owner:** Seif Eldeen Ashraf El Sayed
**Last reviewed:** 2026-12-07 (GitHub status and CI rechecked after the original handover snapshot)
**Workstream:** Trusted Data & Access Control
**Repository:** https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform

---

## 1. Purpose

This document records the current backend architecture, Sandy's integration decisions, Seif's implemented security modules, integration responsibilities, known issues, and the remaining work.

Its purpose is to provide one reliable reference for integrating Seif's security component into the existing shared FastAPI backend.

This document distinguishes between:

- **Implemented:** Code or functionality that exists and has been tested.
- **Agreed / proposed:** Team decisions or integration direction communicated by Sandy.
- **Pending:** Work that has not yet been implemented or verified.
- **Blocked:** Work dependent on another teammate, PR merge, or an agreed technical contract.

The security modules currently exist as standalone components. Passing their unit tests does not mean that authentication, authorization, evidence integrity, or audit functionality is already integrated into the shared application.

Do not create a competing backend, duplicate the shared User model, create a second audit system, or independently modify shared database schemas without coordination.

---

## 2. Project and team responsibilities

The platform combines satellite imagery, geospatial infrastructure data, change detection, verification prioritization, human review, and audit/evaluation workflows.

Seif owns the security and trust layer.

| Team member | Main responsibility | Coordination with Seif |
|---|---|---|
| Sandy Hesham Lotfy | Team leader, backend, architecture, APIs, database, GIS, migrations and integration | User model, authentication integration points, database conventions, storage references, image metadata, route protection |
| Seif Eldeen Ashraf El Sayed | Trusted Data & Access Control | Password hashing, authentication, JWT, RBAC, object-level access, image integrity, provenance, upload safeguards and security testing |
| Mohamed Hany Ibrahim | Feedback, Audit & Evaluation | Unified audit event contract, event names, fields, redaction, retention and persistence coordination |
| Nada Mohamed Abdelrahman | AI & Evidence Quality | Approved image/data handling, AI evidence metadata, source provenance and quality semantics |
| Rana Mohamed Hamdy | Verification Engine & GIS UI | Role-to-action mapping, protected dashboard actions, 401/403 handling, verification cases and evidence-status presentation |

### Team branch conventions

The individual guides specify:

- Sandy: `feature/backend-gis`
- Seif: `feature/security`
- Mohamed: `feature/feedback-audit`
- Nada: `feature/ai-evidence`
- Rana: `feature/nbve-dashboard`

Seif's existing branch is:

`feature/seif-ashraf-security`

The guide's suggested Seif branch name is `feature/security`, but the live remote branch list contains `feature/seif-ashraf-security` and does not contain `feature/security`. The existing security PR uses `feature/seif-ashraf-security`.

Preserve this working branch and its PR history. Do not rename, recreate, delete, or force-push it without an agreed transition.

---

## 3. Current GitHub backend status

### PR #2 — Sandy's backend and GIS implementation

URL:

https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/pull/2

Details from the latest GitHub inspection on December 6, 2026:

- Title: `Complete independent Backend & GIS work`
- Branch: `feature/backend-gis-independent-completion`
- Head commit: `204c06d526744efc1555adf8b526e21951f21ab8`
- Base branch: `main`
- State: Open
- Merged: No
- Mergeable: Yes, according to the latest metadata.

The PR description reports:

- 68 backend tests passed.
- PostGIS integration checks passed.
- The GitHub Actions Python 3.13 test job passed.
- Alembic migration revision and head reported as `085ea6243c38`.

These are results reported by the PR description, not tests independently rerun by Seif.

### PR #2 review and merge plan

Sandy's plan is:

1. Have at least one teammate review the backend changes.
2. Address review feedback.
3. Merge PR #2 when the required checks pass and review requirements are satisfied.
4. Notify Seif once the merge is complete.

The team guide recommends at least one approval before merging into `main`.

Do not assume the backend is available in `main` until GitHub confirms the merge.

### PR #3 — Seif's security implementation

URL:

https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/pull/3

Latest live GitHub status checked on December 6, 2026:

- Head branch: `feature/seif-ashraf-security`
- Base branch: `main`
- State: Open
- Merged: No
- Mergeable: Yes at the latest metadata check.
- Pull-request description: Populated with implementation scope, CI evidence and explicit integration limitations.
- Human approval: None recorded. The only Copilot review entry says it could not perform a review because of quota; this is not a review or approval.

The latest verified security code/workflow run completed successfully on commit `45586fe07ad8438e90632ecb5e3828788bdfd222`:
- 124 security tests passed on Python 3.13.
- `pip check`: no broken requirements.
- `pip-audit`: no known vulnerabilities found in the isolated security-test dependency environment.
- Bandit production-code scan step completed successfully.

Later commits update security documentation and handover records; they do not change the verified Python code or workflow. Always check the PR's latest run before describing current CI status.

Do not merge PR #3 until the required human review and integration expectations have been addressed.

### Current main branch

At the latest inspection:

`d6daa51 Create .gitignore`

The main branch remains at the minimal baseline recorded during the latest check. Sandy's FastAPI/PostGIS backend exists on PR #2's separate branch, not in `main`; Seif's standalone security work exists on PR #3's branch, not in `main`. Both PRs were open and unmerged at the latest check.

PR #2 and PR #3 both modify `.env.example` and `.gitignore`. Reconcile these files during integration: preserve Sandy's database configuration variables, Seif's deliberately invalid `SECURITY_JWT_SECRET=CHANGE_ME` placeholder, and the complete raw/private-data ignore rules. Do not replace one PR's complete file with the other's.

Always recheck the current state before making Git decisions.

---

## 4. Backend architecture and current API surface

Sandy's backend branch contains:

- FastAPI application.
- SQLAlchemy database models.
- Pydantic request and response schemas.
- Database session management.
- PostgreSQL/PostGIS support.
- SQLite development/testing support.
- Alembic migrations.
- Raster metadata services.
- API routers.
- Automated backend tests.
- Documentation and data contracts.

### Existing implemented API resources

| Endpoint | Purpose |
|---|---|
| `/health` | Backend health check |
| `/api/v1/monitoring-areas` | Monitoring-area management |
| `/api/v1/infrastructure-assets` | Infrastructure asset management |
| `/api/v1/images` | Satellite image metadata registration and retrieval |
| `/api/v1/detections` | Detection management and related queries |

### Planned resources / awaiting team contracts

- `/api/v1/permits`
- `/api/v1/forecasts`
- `/api/v1/verification-cases`
- `/api/v1/feedback`

These endpoints must not be assumed to exist as completed backend features until their owners provide and integrate the required contracts.

### Existing authentication state

The current backend image and detection routers use FastAPI dependency injection for database sessions.

They did not include authentication or authorization dependencies at the time of inspection.

Sandy wants the existing FastAPI dependency-injection mechanism used for authentication and authorization.

There must not be a separate authentication service or duplicate backend.

---

## 5. Sandy's proposed User model and role contract

Sandy provided the following initial integration design.

She will handle the SQLAlchemy User model, database migration, and integration into the existing database structure.

### Proposed User model fields

| Field | Type / requirement |
|---|---|
| `id` | UUID primary key |
| `email` | Required, unique |
| `hashed_password` | Required for local password authentication |
| `full_name` | Optional |
| `role` | Role enum |
| `is_active` | Boolean |
| `created_at` | Timestamp |
| `updated_at` | Timestamp |

### Initial prototype roles

Sandy proposed a single role per user:

- `admin`
- `analyst`
- `reviewer`

Multiple roles per user are not required for the initial prototype.

The previous standalone RBAC implementation used:

- `administrator`
- `analyst`
- `reviewer`
- `manager`

Seif has already aligned the local RBAC role identifiers to Sandy's proposed values.

The old `manager` role has been removed from the active role implementation.

The old `administrator` identifier has been replaced by `admin`.

**Important:** The role identifiers are aligned. The v0.2 case-action matrix has now been encoded in `security/authorization/case_access.py` and covered by tests; it remains a pure helper until connected to the approved shared User model, FastAPI routes and database-backed case scope. Audit and other non-case permissions still require their owners' contracts.

### Responsibilities

Sandy:
- Create the shared SQLAlchemy User model.
- Create the required migration.
- Integrate it with the existing database structure.

Seif:
- Integrate Argon2id password verification.
- Provide authentication dependencies.
- Provide role and permission checks.
- Connect authentication to the existing User record.
- Enforce server-side authorization and object-level access.
- Add security-specific integration and API tests.

Do not create another User model or duplicate the existing database structure.

---

## 6. Authentication, access tokens, refresh tokens and logout

Sandy's proposed initial authentication strategy:

### Access tokens

- JWT access tokens.
- Default lifetime: 15 minutes.
- Expiry should remain configurable.

Seif already has standalone JWT utilities implementing:

- HS256 signing.
- Token creation and decoding.
- Required claims: `sub`, `role`, `iat`, `exp`, `jti`.
- Signature verification.
- Expiration checking.
- Secret validation.

The current JWT subject is a string. A UUID User ID can be represented as its string form in the token.

The integration must resolve the authenticated subject to the actual User record.

The authoritative role and account status must be checked against the shared User record. Do not trust an outdated role claim as the sole source of authorization.

### Refresh tokens

Sandy proposes:

- Refresh tokens with a longer configurable expiry.
- Refresh tokens stored securely as hashed values in the database.
- A session or refresh-token database record.
- Token rotation.
- A used refresh token must not be reusable.

The exact shared refresh-session model and ownership of its implementation must be coordinated with Sandy before adding a new database table.

### Logout and revocation

Sandy proposes:

- Logout revokes the current refresh-token session.
- Refresh-token rotation prevents reuse.
- Revocation must be enforced through the shared session/refresh-token storage.

Seif's existing access-token utility is not a complete refresh-token or logout implementation.

### Inactive users

Inactive users must not:

- Authenticate.
- Access protected endpoints.

The authentication dependency must verify `is_active` using the authoritative User record.

### Password handling

Seif's standalone password module already implements Argon2id password hashing, verification and rehash checking.

The `hashed_password` value in Sandy's User model will store the resulting password hash, not a plaintext password.

Plaintext passwords, access tokens, refresh tokens and signing secrets must not appear in audit records or application logs.

---

## 7. FastAPI authentication and authorization integration

Sandy's integration direction:

- Use FastAPI's dependency-injection system.
- Seif provides authentication dependencies and role/permission checks.
- Sandy attaches those dependencies to existing protected API routes.
- The existing health endpoint remains public.
- Data-related routes are protected according to their sensitivity.

### Seif's responsibilities

1. Provide a dependency that extracts and validates the access token.
2. Resolve the token subject to the shared User record.
3. Reject invalid, expired, revoked, or missing authentication.
4. Reject inactive users.
5. Load the authoritative role from the database.
6. Provide reusable role/permission dependencies.
7. Enforce object-level access using authoritative database ownership or assignment information.
8. Return the agreed authentication/authorization errors.
9. Write API tests for protected resources.

### Authorization response conventions

Proposed behavior:

- `401 Unauthorized`: missing, invalid, expired, or otherwise unacceptable authentication.
- `403 Forbidden`: authenticated user lacks the required permission.

The precise handling of restricted-resource existence and response details must be coordinated with Sandy and the relevant owners.

### Public routes

The `/health` endpoint should remain public.

Swagger documentation and OpenAPI routes should only be public if the team explicitly agrees.

### Route protection

The following resources require a route-by-route decision:

- Monitoring areas.
- Infrastructure assets.
- Satellite images.
- Detections.
- Future permit records.
- Future verification cases.
- Future forecasts.
- Future feedback and audit resources.

Do not protect or expose endpoints based solely on frontend visibility. Authorization must be enforced by the backend.

---

## 8. Current RBAC implementation and permission proposal

Seif's current local RBAC implementation is:

`security/authorization/rbac.py`

It contains:

- `Role`
- `Permission`
- `ROLE_PERMISSIONS`
- `AuthorizationError`
- `has_permission()`
- `require_permission()`
- `is_object_in_scope()`
- `require_object_scope()`
- `can_access_permit_record()`
- `can_access_audit_event()`

### Current role values

- `admin`
- `analyst`
- `reviewer`

### Current permission identifiers

- `view_imagery`
- `view_permit_records`
- `create_case`
- `submit_analysis`
- `review_case`
- `manage_users`
- `view_audit_events`
- `manage_security_settings`

### Current proposed permission mapping

| Action | Admin | Analyst | Reviewer |
|---|---|---|---|
| View approved imagery | Yes | Yes | Yes |
| View permit records | Scoped / approved | No | Scoped / approved |
| Create analysis case | Yes | Yes | No |
| Submit analysis | Yes | Yes | No |
| Review case / decision | Yes | No | Yes |
| Manage users and roles | Yes | No | No |
| View security/audit events | Yes | No | Scoped review events |
| Change system security settings | Yes | No | No |

The admin role currently receives all defined permissions.

The analyst and reviewer assignments preserve the earlier permission proposal.

### Important pending decisions

- Exact permission requirements for every protected endpoint.
- Whether reviewers can view only events related to assigned cases.
- Which permit fields each role can access.
- Case ownership and assignment rules.
- Team-level versus individual access.
- Whether additional role-specific restrictions are required.

Object-level permissions must be checked using the authoritative database record, not only IDs supplied by the frontend or request body.

The current helper functions are standalone building blocks, not database-backed authorization enforcement.

---

## 9. Image registration, original-file storage and SHA-256 integrity

Sandy will handle backend image metadata model and migration integration.

### Current SatelliteImageDB fields

The backend branch currently contains:

- `id`
- `monitoring_area_id`
- `provider`
- `file_reference`
- `acquired_at`
- `crs`
- `width`
- `height`
- `band_count`

The existing model does not yet include the complete integrity/provenance fields proposed below.

### Sandy's proposed image integrity direction

The SatelliteImage record should include:

- Image ID and metadata.
- Original file reference or storage key.
- SHA-256 hash.
- Hash calculation timestamp.
- Source/provider information.
- Acquisition date.
- Relevant CRS and raster metadata.
- Provenance information, including source and registration details.

### Original image preservation

Sandy's direction:

- Preserve the original satellite image unchanged.
- Calculate the SHA-256 hash from the original file during registration.
- Do not modify the original image during hash calculation.
- Keep original images in an approved local or shared storage location outside Git.
- Store file references and integrity metadata in the database rather than storing large raster files directly in database rows.

Sandy owns backend image-registration and metadata integration.

### Existing backend image handling

The backend already has raster metadata extraction through its Rasterio-based service and image-registration preparation logic.

The current image API registers metadata and a file reference.

The backend does not yet provide production upload or production object-storage ownership.

### Decisions still required

1. Exact approved storage location.
2. Access permissions for the storage location.
3. Whether the storage reference is a local path, object key, or another approved identifier.
4. How original files are protected against overwrite.
5. Canonical SHA-256 field names and storage location.
6. Who calculates and verifies hashes in the registration workflow.
7. How failed integrity verification affects evidence status.
8. Which audit event is generated when integrity verification fails.
9. How derived image files are associated with their original files.

Do not create a duplicate image or provenance database model without agreement.

### Seif's integrity implementation

Existing files:

- `security/integrity/hashing.py`
- `security/integrity/verification.py`
- `security/integrity/provenance.py`

The implementation provides:

- Streaming SHA-256 calculation.
- Digest verification.
- Integrity statuses: `VERIFIED`, `MISMATCH`, `MISSING`, and `ERROR`.
- Provenance metadata validation.
- Parent/derivative references and processing history validation.

These are currently standalone components.

They still need integration with the shared database, approved storage location and actual image-registration workflow.

---

## 10. Raster validation and upload safeguards

Seif's standalone upload validator currently checks:

- Filename.
- File extension.
- File size.
- Initial file-signature bytes.
- Streaming SHA-256.

The current validator does not fully parse the raster.

A TIFF-like header can pass the initial signature check even if the rest of the file is malformed.

The shared backend already uses Rasterio to parse actual raster metadata during its registration preparation process.

### Required integration work

1. Keep the early upload checks.
2. Parse the actual uploaded raster using the approved raster library.
3. Reject malformed or unsupported raster files.
4. Apply approved storage-root restrictions.
5. Reject unsafe filenames and control characters.
6. Calculate the SHA-256 hash from the original file.
7. Ensure the metadata and hash refer to the same original file.
8. Test malformed images with plausible signatures.
9. Ensure files do not overwrite original evidence.
10. Keep original imagery and restricted datasets outside Git.

The upload validator should not be treated as a replacement for the shared backend's raster parser.

---

## 11. Evidence provenance and derivative lineage

Seif has implemented a Pydantic provenance model in:

`security/integrity/provenance.py`

It includes:

- Evidence ID.
- Source provider.
- Source dataset reference.
- Acquisition date.
- Received timestamp.
- File identifier.
- Original filename.
- Hash algorithm.
- Content digest.
- Access classification.
- Integrity status.
- Parent evidence ID.
- Processing version.
- Processing history.
- Registered-by identity.

The provenance model currently uses `file_identifier`. The design document also refers to fields such as `storage_object_key`, `media_type`, and `file_size_bytes`.

These names and fields must be aligned with Sandy's canonical backend metadata schema before persistence.

### Required integration work

- Agree canonical provenance field names.
- Agree which fields belong to SatelliteImageDB and which belong to an evidence/provenance record.
- Preserve original image metadata and identity.
- Store derivatives separately.
- Link derivatives to their parent/original evidence.
- Persist processing history.
- Protect evidence provenance from unauthorized modification.
- Validate parent/derivative relationships and prevent invalid lineage.
- Store and verify the SHA-256 digest.
- Ensure missing and modified files are not silently treated as trusted.

Do not create another database schema before agreeing on the shared design.

---

## 12. Shared audit integration

Seif's standalone audit module is:

`security/audit/events.py`

It currently provides:

- Typed audit event models.
- Event IDs.
- UTC timestamps.
- Actor and target identifiers.
- Event types.
- Outcomes.
- Validation of sensitive fields and identifiers.
- Structured JSON logging.

Existing event types include:

- `auth.login.success`
- `auth.login.failure`
- `authorization.access_denied`
- `user.role_changed`
- `file.upload_rejected`
- `evidence.integrity_mismatch`

### Current limitations

The standalone module logs events through Python logging.

It does not yet provide:

- Shared persistent audit storage.
- A complete unified business/security event catalogue.
- Database-backed retention.
- Append-only storage guarantees.
- A fully integrated event service.
- End-to-end audit tests against the shared backend.

### Responsibilities

Seif and Mohamed must agree on:

- Event names.
- Required event fields.
- Actor identity.
- Target/resource identity.
- Event outcome.
- Timestamp conventions.
- Redaction.
- Audit viewer permissions.
- Event retention.
- Security and business event relationships.

Sandy owns the database persistence conventions and backend integration.

The team should use one shared audit service rather than creating separate competing audit systems.

Sensitive passwords, access tokens, refresh tokens, JWT secrets and restricted data must not appear in logs.

---

## 13. Python version and shared dependencies

### Shared Python version

Sandy confirmed Python 3.13 as the current shared backend and CI version.

Seif previously used Python 3.11.9 in `.venv`. A separate Python 3.13 environment, `.venv313`, was subsequently created on the Windows workstation. The latest verified repeatable test evidence is GitHub Actions on Python 3.13.18; rerun the local suite after pulling the current branch to verify the exact Windows working copy.

### Required environment plan

1. Keep the existing `.venv` intact.
2. Use the existing `.venv313` for local Python 3.13 verification after pulling the latest branch.
3. Install Sandy's backend requirements only after PR #2/backend integration direction is confirmed.
4. Add security dependencies to the shared root requirements only after checking and agreeing the final dependency set.
5. Run the complete backend and security test suites once the shared backend is integrated.
6. Record actual local and CI results separately.

### Dependency rules

The root `requirements.txt` on Sandy's backend branch is the shared dependency source of truth.

At the last inspection, it included FastAPI, SQLAlchemy, Pydantic, Pydantic Settings, Rasterio, Alembic and other backend dependencies.

The security-specific packages `argon2-cffi` and `PyJWT` were not listed in that inspected version.

Before changing dependencies:

- Recheck the latest shared requirements file.
- Check whether another teammate has added the packages.
- Add only missing dependencies with Sandy's agreement.
- Do not create a duplicate requirements file.
- Do not use `pip freeze` from Seif's standalone environment to overwrite the shared requirements.

The old `.venv` remains useful as a known Python 3.11 test environment.

---

## 14. Security implementation completed by Seif

### Design documentation

Created under `docs/security/`:

- `asset_inventory.md`
- `backend-integration-handover.md`
- `decisions-and-handover.md`
- `rbac_matrix.md`
- `security_requirements.md`
- `security_testing.md`
- `threat_model.md`
- `trusted_evidence_design.md`

### Standalone security modules

| File | Responsibility |
|---|---|
| `security/authentication/password.py` | Argon2id password hashing, verification and rehash checks |
| `security/authentication/token.py` | JWT creation, decoding, signature verification and expiry |
| `security/authorization/rbac.py` | Role/permission checks and object-scope helpers |
| `security/config.py` | Validated security settings and secret configuration |
| `security/integrity/hashing.py` | Streaming SHA-256 calculation |
| `security/integrity/verification.py` | Integrity verification outcomes |
| `security/integrity/provenance.py` | Provenance and processing-event validation |
| `security/uploads/validation.py` | Filename, extension, size, signature and hashing checks |
| `security/audit/events.py` | Typed audit events and structured JSON logging |
| `security/tests/` | Standalone security unit tests |
| `security/reports/` | Security scan report snapshots |

### Important integration boundary

These modules have not yet been fully connected to:

- Shared FastAPI routes.
- Sandy's User model.
- Persistent refresh-token/session storage.
- Shared database-backed RBAC.
- Real object ownership/assignment queries.
- Persistent evidence/provenance records.
- Shared audit storage.
- Frontend authentication.
- The complete image-registration and evidence workflow.

---

## 15. Latest verified security tests and automated checks

### GitHub Actions — Python 3.13

Latest verified code/workflow revision:

`45586fe07ad8438e90632ecb5e3828788bdfd222`

Both the push workflow and pull-request workflow completed successfully:

- Push run: https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/actions/runs/47726563573
- Pull-request run: https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/actions/runs/47726568582
- Python: 3.13.18
- Security tests: **124 passed in 1.07 seconds**
- `pip check`: **No broken requirements found**
- `pip-audit`: **No known vulnerabilities found** in the isolated security-test dependency environment
- Bandit production-code scan step: completed successfully

The workflow installs an isolated set of test/security packages. It does not audit Sandy's backend `requirements.txt` while PR #2 is separate and unmerged. The Bandit workflow scan covers `security/` excluding tests; it is not a scan of the full shared application.

### Test scope

The 124 tests cover standalone password hashing, JWT validation, configuration, role/permission helpers, object-scope helper behavior, v0.2 case-action policy and v1/v2 reviewer-assignment rules, SHA-256 integrity, provenance validation, typed audit events, upload validation, and upload-policy immutability.

They do not exercise real API login, refresh-token rotation, logout, protected FastAPI routes, database-backed ownership/assignment checks, persistent audit records, or image-registration integrity persistence.

### Other security checks

- The repository contains prior Bandit and pip-audit report files. Treat those as historical report snapshots; the current CI checks above are the fresh evidence for the standalone security code and isolated dependencies.
- Gitleaks 8.30.1 was run on 7 December 2026 at current PR #3 head `4b1a6ce446a45106cee99bea4d4f8d89d4158df1`: 103 commits (approximately 471,255 bytes) and the working tree (approximately 727,834 bytes) returned zero findings. The working-tree scan excluded only `.venv/` and `.venv313/`; default detection rules remained enabled. Repeat the scans after subsequent security-relevant source changes and before final release.
- OWASP ZAP has not been reported as run against an authorized local integrated application. Only run it against the team's own test instance with permission.
- Do not claim the shared backend or production deployment has passed security testing based on the standalone workflow.

---

## 16. December 6 security updates and GitHub state

### JWT example configuration

File: `.env.example`

The committed example uses:

```env
SECURITY_JWT_SECRET=CHANGE_ME
```

This placeholder is intentionally too short to pass the minimum 32-byte validation. Create a unique local secret in a private, ignored `.env`; never copy a real signing secret into Git.

### RBAC contract alignment

The active role identifiers in `security/authorization/rbac.py` are:

```python
class Role(str, Enum):
    ADMIN = "admin"
    ANALYST = "analyst"
    REVIEWER = "reviewer"
```

These identifiers match the initial roles proposed by Sandy. The role-to-permission mapping remains an integration proposal; do not treat it as final route-level policy until the team confirms each permission and object-scope rule.

### v0.2 case-action policy preparation

A pure policy helper now maps the accepted v0.2 case actions to admin, analyst and reviewer roles. It models v1 with no assignments and v2 with reviewer-only assigned-case access. Analysts can view permit status but not permit details; admins/reviewers can pass the case-action permission check, but permit payload disclosure must still pass the separate permit-record scope check. The helper is covered by 17 focused unit tests and is not wired into FastAPI or database queries.

A separate evidence mapping note was added at docs/security/trusted-evidence-metadata-mapping.md. It maps Nada's metadata and detection payload to the existing integrity/provenance controls without creating shared models or migrations.

### Upload-policy hardening

`UploadPolicy` now makes a defensive copy of its signature mapping and exposes it through `MappingProxyType`. This prevents callers from mutating accepted file signatures after policy validation. A regression test covers mutation of both the original mapping and the policy view.

### Current remote/local distinction

The security code, workflow and documentation changes described in this handover have been committed to the remote branch `feature/seif-ashraf-security` and are part of PR #3. The Windows working copy must first pull the current remote branch before local verification.

Do not assume the local clone contains the latest commits until `git pull --ff-only origin feature/seif-ashraf-security` succeeds. Do not stage or commit `.env`, secrets, raw imagery, permit data, local databases, or other restricted files.

The automated results above describe the standalone security work only. They do not establish successful integration with the shared FastAPI backend.

---

## 17. Remaining findings and integration requirements

### Authentication

- Connect Argon2id helpers to Sandy's User model.
- Implement the login flow.
- Integrate access-token issuance and verification.
- Resolve UUID user IDs correctly.
- Check `is_active`.
- Load the authoritative database role.
- Implement refresh-token hashing and storage.
- Implement rotation and reuse rejection.
- Implement logout and session revocation.
- Add authentication tests.

### Authorization

- Confirm the full permission matrix.
- Add FastAPI authentication dependencies.
- Add reusable permission dependencies.
- Protect sensitive data routes.
- Enforce object-level ownership and assignment.
- Apply least privilege to permit and sensitive infrastructure records.
- Test cross-user and cross-case access.

### Evidence integrity

- Agree the storage location and file-reference contract.
- Preserve original imagery.
- Parse actual raster files.
- Calculate SHA-256 during registration.
- Persist digest and provenance fields.
- Verify hashes against the original files.
- Reject missing, modified and mismatched files as trusted evidence.
- Ensure derivatives have correct parent references.
- Emit the agreed audit event on integrity failure.

### Audit integration

- Agree the shared audit event catalogue with Mohamed.
- Integrate with Sandy's persistence conventions.
- Ensure events are structured and safely redacted.
- Define retention and append-only expectations.
- Add audit access tests.

### Security hardening

- Restrict hashing to approved storage roots.
- Reject filename control characters.
- Protect provenance from unauthorized changes.
- Validate all shared dependencies.
- Run full backend regression tests.
- Run Bandit, pip-audit and Gitleaks against the integrated code.
- Run OWASP ZAP only against the team's authorized local test instance.
- Review logs and repository contents for secrets and restricted data.

---

## 18. Integration sequence

### Phase A — Finish the standalone security changes

1. Complete the `.env.example` fix.
2. Complete RBAC alignment.
3. Keep security test-count documentation aligned with the latest verified CI result: 124 passed in 1.07 seconds on PR #3 head `45586fe07ad8438e90632ecb5e3828788bdfd222`.
4. Check all relevant documentation for stale role references.
5. Rerun the full security suite.
6. Regenerate Bandit, pip-audit and Gitleaks evidence.
7. Prepare a meaningful PR description.
8. Obtain Sandy's manual review and address feedback.

### Phase B — Prepare the shared Python/backend environment

1. Confirm PR #2 review and merge status.
2. Confirm the Seif branch naming transition with Sandy.
3. Fetch the latest remote branches.
4. Merge the updated `main` into the agreed security branch after PR #2 is merged.
5. Use the existing `.venv313` environment on Seif's Windows workstation and verify `python --version` reports Python 3.13.
6. Do not recreate the environment unless it is broken; keep `.venv` (Python 3.11) separate.
7. Install the shared backend requirements.
8. Confirm security package compatibility.
9. Add approved security dependencies to the shared requirements file if missing.
10. Run both backend and security tests.

### Phase C — Integrate authentication and authorization

1. Inspect Sandy's actual User model and migration.
2. Integrate password hashing and verification.
3. Implement login and access-token issuance.
4. Integrate access-token validation.
5. Implement refresh-token hashing, storage and rotation.
6. Implement logout and session revocation.
7. Reject inactive users.
8. Load the authoritative user role.
9. Implement FastAPI authentication dependencies.
10. Implement role/permission dependencies.
11. Protect the approved API routes.
12. Enforce database-backed object ownership/assignment.
13. Coordinate UI behavior with Rana.
14. Add API-level tests.

Required authentication tests include:

- Successful login.
- Incorrect password.
- Missing token.
- Invalid token.
- Expired token.
- Revoked refresh token.
- Refresh-token reuse.
- Logout.
- Inactive user.
- Correct 401/403 behavior.
- Role/route combinations.
- Cross-user and cross-case object access.

### Phase D — Integrate image integrity and provenance

1. Agree the canonical image/evidence schema with Sandy.
2. Agree approved local/shared file storage.
3. Preserve original imagery.
4. Parse actual raster files.
5. Restrict storage references to approved locations.
6. Calculate SHA-256 from the original file.
7. Persist hash metadata and provenance.
8. Preserve derivative lineage.
9. Implement verification in the image workflow.
10. Prevent mismatched/missing evidence from being presented as verified.
11. Emit the agreed security audit event.

Required tests:

- Valid image.
- Modified image.
- Missing image.
- Wrong file reference.
- Malformed raster with a valid-looking signature.
- Oversized file.
- Unsupported type.
- Unsafe filename.
- Path traversal.
- Derivative lineage validation.

### Phase E — Integrate shared audit and complete hardening

1. Agree the unified audit event contract with Mohamed.
2. Agree database persistence conventions with Sandy.
3. Add security and business audit events to the shared audit service.
4. Implement safe redaction.
5. Agree retention and append-only expectations.
6. Add audit access tests.
7. Run full API regression.
8. Run authorized local OWASP ZAP scans.
9. Rerun Bandit, pip-audit and Gitleaks.
10. Review secrets and restricted-data handling.
11. Document findings, scope, severity, remediation and accepted limitations.
12. Complete the security report and handover checklist.

### Phase F — Final review and delivery

- Ensure all required tests pass.
- Confirm the shared backend integration is functioning.
- Verify the final User model and route permissions.
- Verify image integrity and provenance persistence.
- Verify the unified audit behavior.
- Obtain the required teammate approvals.
- Merge only through reviewed pull requests.
- Never commit directly to `main`.

---

## 19. Immediate team coordination questions

### Sandy

- Confirm PR #2 review and merge timing.
- Provide the actual User model and migration when ready.
- Provide the protected-route inventory.
- Confirm the shared auth dependency integration point.
- Confirm the refresh-token/session storage model and ownership.
- Provide the updated SatelliteImage/evidence schema.
- Confirm approved image storage location and access permissions.
- Confirm SHA-256 calculation and verification integration.

### Mohamed

- Confirm unified audit event names.
- Confirm security/business event fields.
- Confirm redaction rules.
- Confirm retention and persistence requirements.
- Confirm who can view which audit events.

### Nada

- Confirm approved image formats and data permissions.
- Provide an example AI detection/evidence metadata payload.
- Confirm image/model provenance expectations.
- Confirm evidence-quality and uncertainty fields.

### Rana

- Confirm protected dashboard actions.
- Confirm role-to-action mapping.
- Confirm case assignment and reviewer scope.
- Confirm the verification workflow status vocabulary.
- Confirm the expected UI handling of 401 and 403 responses.

---

## 20. Security and data-handling safeguards

These principles must remain in force throughout integration:

- Use only imagery and permit data the team is authorized to access and process.
- Approval to use satellite imagery does not automatically grant access to permit records; each source needs its own access controls.
- A missing permit record means unverified or no record found; it is not proof of illegal construction.
- AI predictions must communicate uncertainty.
- Verification and regulatory decisions must remain subject to authorized human review.
- Keep `.env`, actual credentials, JWT secrets, passwords, access tokens and refresh tokens out of Git.
- Keep restricted imagery, permit records, model checkpoints and large raw datasets outside Git.
- Never overwrite original evidence without an approved process.
- Keep commits small and pull requests reviewable.
- Do not push directly to `main`.
- Do not create duplicate database models, user tables, image tables or audit systems.
- Never treat local unit-test success as proof of production integration.

---

## 21. Final Status Summary

### Completed as standalone work

- Security threat modelling and design documentation.
- Argon2id password hashing and verification.
- JWT access-token creation and validation utilities.
- Validated security configuration.
- RBAC helpers and object-scope checks.
- Alignment with Sandy's proposed initial roles: `admin`, `analyst`, `reviewer`.
- Streaming SHA-256 calculation and verification.
- Evidence provenance validation.
- Upload filename, size and signature validation.
- Typed audit event validation and structured JSON logging.
- Standalone security unit tests.

### Latest verified automated results

Latest verified security CI revision: `45586fe07ad8438e90632ecb5e3828788bdfd222`.

- Python 3.13 security suite: **124 passed in 0.91 seconds**.
- `pip check`: no broken requirements.
- `pip-audit`: no known vulnerabilities in the isolated security-test dependency environment.
- Bandit production-code scan step: passed.
- Both push and pull-request workflow runs completed successfully.

Subsequent commits updated documentation and the handover. Pull the current remote branch before local verification.

### Remote delivery status

- Branch: `feature/seif-ashraf-security`.
- PR #3: open, targeting `main`, not merged.
- All changes on the current remote branch are committed and visible in PR #3.
- The guide's suggested name `feature/security` is not present on the remote; do not rename the active branch without agreement.
- Latest Gitleaks scan (7 December 2026) at `4b1a6ce446a45106cee99bea4d4f8d89d4158df1`: 103 commits and current working tree scanned, zero findings within the documented scope.
- PR #2 remains a separate open backend PR. Both PRs modify `.env.example` and `.gitignore`; reconcile the combined files during integration.

### Still unfinished

- Shared User model integration.
- FastAPI authentication dependencies.
- Login, refresh-token rotation and logout/revocation.
- Server-side route and object-level RBAC enforcement.
- Persistent evidence integrity and provenance.
- Shared persistent audit integration.
- Integrated API security tests.
- Repeat Gitleaks after subsequent security-relevant source changes and before release; the 7 December 2026 scan is recorded at the then-current PR #3 head.
- Agreement with Nada on approved image formats, data permissions, AI evidence payload, image/model provenance, evidence quality and uncertainty metadata.

### GitHub status

At the latest verified inspection on December 6, 2026:

- PR #2: Open and unmerged.
- PR #3: Open and unmerged.
- Existing Seif branch: `feature/seif-ashraf-security`.

Recheck GitHub before acting because these states can change.

---

## 22. How to Resume This Work

At the beginning of a new session:

1. Read this document completely.
2. Inspect the local project repository.
3. Verify the current branch and working tree.
4. Fetch the latest remote changes.
5. Check the current status of PR #2 and PR #3.
6. Confirm Sandy's latest integration decisions.
7. Continue only from the verified current state.

### Windows project directory

```cmd
C:\Users\Go Plus\Desktop\year 4\sem 1\gard-project\Space-Based-Infrastructure-Intelligence-Platform
```

### Start CMD

```cmd
cd /d "C:\Users\Go Plus\Desktop\year 4\sem 1\gard-project\Space-Based-Infrastructure-Intelligence-Platform"
```

### Activate the existing environment

```cmd
call .venv\Scripts\activate.bat
```

### Initial inspection commands

```cmd
git status -sb
git branch --show-current
git remote -v
git fetch origin
git branch -avv
git log -5 --oneline --decorate
python --version
python -m pytest security\tests -v
```

Never assume an earlier branch, commit, test result, PR status or teammate decision is still current.

**Next practical priority:** Pull the current remote security branch, rerun local tests and the latest full-history Gitleaks scan, then proceed with shared-backend integration after PR #2 and the required team contracts are available.

---

**End of Backend Integration Handover.**

Update this document after significant changes. Record the date, completed work, test evidence, current branch and commit, review status, and remaining blockers.
