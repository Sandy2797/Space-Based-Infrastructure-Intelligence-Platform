# Security Decisions and Team Handover

## Live repository state — 7 December 2026

Repository: https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform

- Security branch: `feature/seif-ashraf-security`.
- Security pull request: [PR #3](https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/pull/3), targeting `main`, open and unmerged at the latest check.
- Backend pull request: [PR #2](https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/pull/2), targeting `main`, open and unmerged at the latest check.
- The live branch list includes `feature/seif-ashraf-security`; it does not include the guide's suggested `feature/security` branch name. Preserve the existing branch and PR history; do not rename or force-push it without an agreed transition.
- The two PRs both modify `.env.example` and `.gitignore`. Reconcile those shared files carefully when integrating the PRs; preserve Sandy's database configuration placeholders and all required data-ignore rules.

The main branch is a minimal baseline because PR #2 has not merged. The backend implementation does exist on Sandy's separate PR branch and includes FastAPI, SQLAlchemy models, Pydantic schemas, database sessions, migrations, and the current API resources. Do not describe the entire repository as having no backend code without qualifying that branch distinction.

## Implemented standalone security components

The security branch contains:
- Argon2id password hashing, verification and rehash checks.
- HS256 access-token creation and validation with required claims and configurable short expiry.
- Role and permission helper functions using the proposed initial roles `admin`, `analyst`, and `reviewer`.
- Streaming SHA-256 calculation and integrity verification.
- Immutable provenance/processing-history validation.
- Typed security audit-event validation and structured JSON logging.
- Upload filename, extension, signature, size and SHA-256 validation.
- Pure case-action authorization policy for Rana's v0.2 roles/actions, including v1 no-assignment and v2 assigned-reviewer rules.
- Trusted-evidence metadata mapping note linking Nada's GeoTIFF/detection fields to the existing SHA-256 and provenance controls; no database schema or storage contract is assumed.
- Gitleaks 8.30.1 re-run on 7 December 2026 at current PR #3 head `6fa7e806b42acba3a0a34f3a052f186512fb1ac4`: 111 commits (approximately 474,086 bytes) and working tree (approximately 728,521 bytes) scanned, zero findings; only `.venv/` and `.venv313/` excluded from the working-tree scan.
- Standalone Python 3.13 security tests and GitHub Actions checks.

These are reusable building blocks, not a completed integrated authentication or evidence system.

## Confirmed and pending decisions

### Sandy — backend, database and integration
Proposed User model contract:
- UUID primary key.
- Unique email.
- Argon2id password hash in `hashed_password`.
- Optional full name.
- One role from `admin`, `analyst`, `reviewer`.
- `is_active` and created/updated timestamps.

Proposed authentication strategy:
- JWT access tokens with a 15-minute default.
- Longer-lived refresh tokens stored as hashes in a shared database session/token record.
- Rotation and reuse rejection.
- Logout revocation.
- The authenticated user's active status and authoritative role must be checked against the User record.

Sandy owns the shared User model, migrations, database integration, SatelliteImage schema/storage integration and shared backend patterns. Seif must not create a second User/session model or independently write shared migrations.

Open handovers:
- Actual User model and migration.
- Auth dependency integration point and protected-route list.
- Refresh-session model and ownership.
- Approved image-storage root/reference format.
- Canonical persistent hash/provenance fields.
- Shared dependency-file update and integration branch/merge sequence.

### Mohamed — shared audit
Agree one shared audit vocabulary/service and persistence model. Confirm event names, actor/resource identifiers, timestamps, outcome, correlation ID, safe metadata, redaction, access policy and retention. Do not create a second persistent audit system. The current Seif module only validates and logs structured JSON; it does not persist events.

### Nada — AI and evidence quality
Confirm approved imagery/data permissions, accepted raster formats and limits, source/provenance fields, AI output/evidence-quality metadata, model version and uncertainty semantics. Do not commit restricted imagery, permit records, model checkpoints or private datasets.

### Rana — verification UI
Confirm protected dashboard actions, case ownership/assignment semantics, role-to-action mapping and expected 401/403 frontend behaviour. UI hiding is not a substitute for backend authorization.

## Security policy assumptions that remain in force

- Deny by default and enforce access on the server.
- Check object-level authorization against authoritative database records, not request-supplied IDs.
- Permit-data access is separate from imagery access.
- Missing permit records mean unverified/no record found, not proof of illegality.
- Preserve original imagery and create separate derivatives with traceable parent/processing history.
- SHA-256 detects changes relative to a trusted stored digest; it does not prove supplier identity.
- Predictions communicate uncertainty and support human review; they are not guaranteed events or legal determinations.
- Never commit `.env`, real credentials, restricted imagery, permit records, or large raw datasets.

## Verification

Latest verified security CI result on PR #3 head `45586fe07ad8438e90632ecb5e3828788bdfd222`:
- Python 3.13 security suite: 124 passed in 1.07 seconds.
- `pip check`: no broken requirements.
- `pip-audit`: no known vulnerabilities in the isolated security-test environment.
- Bandit production-code step: completed successfully.

The workflow audits its isolated security-test dependencies, not Sandy's backend dependency set while PR #2 remains separate. The case-action unit tests cover v1 reviewer access without assignments and v2 assigned-only reviewer scope.

## Working rules

- Keep Seif's work on the existing security feature branch unless a branch transition is explicitly agreed.
- Use small commits and pull requests; do not commit directly to `main`.
- Do not force-push or rewrite shared history.
- Do not create duplicate shared models, database migrations or audit services.
- Keep every assumption and unconfirmed contract marked as proposed or pending.
