# Backend Integration Handover — Trusted Data & Access Control

Last reviewed: 2026-11-30

## Purpose

Record the backend facts confirmed by Sandy and the integration points for Seif's security component. This is an integration note, not an approval of the final security policy.

## Backend status verified on GitHub

- Sandy's backend implementation is on `feature/backend-gis-independent-completion`.
- PR #2, "Complete independent Backend & GIS work", is open against `main` and awaits review. Do not assume the backend is already part of `main`.
- The PR description reports 68 backend tests passing, PostGIS integration checks passing, and the GitHub Actions Python 3.13 test check passing. These are the PR's reported results, not tests rerun by Seif.
- The backend tree includes FastAPI routers, SQLAlchemy models, Pydantic schemas, database setup, services, migrations, documentation and tests.

## Current API surface in Sandy's backend branch

Implemented:
- `/health`
- `/api/v1/monitoring-areas`
- `/api/v1/infrastructure-assets`
- `/api/v1/images`
- `/api/v1/detections`

Planned / awaiting owner contracts:
- `/api/v1/permits`
- `/api/v1/forecasts`
- `/api/v1/verification-cases`
- `/api/v1/feedback`

The current image and detection routers use FastAPI dependencies for database sessions, but do not yet include authentication/authorization dependencies.

## User and authentication ownership

- The backend does not yet have a finalized User model or role storage.
- Seif owns the authentication and access-control integration design.
- Authentication must be integrated into the shared FastAPI backend; do not create a separate authentication service or duplicate user database.
- Before implementation, agree on user fields, role representation, password hash storage, token/session strategy, expiry, revocation/logout, secret configuration, and the route-level permission matrix with Sandy and Rana.

## Image registration and integrity

The current `SatelliteImageDB` model stores:
- `id`
- `monitoring_area_id`
- `provider`
- `file_reference`
- `acquired_at`
- `crs`
- `width`
- `height`
- `band_count`

The image registration service reads raster metadata and preserves the original file; the API registers metadata and a file reference. The backend does not currently upload or own raster-file storage.

A `sha256_hash` column has not yet been added. Sandy proposed adding a nullable field through a database migration after the team agrees on the integrity workflow and ownership of hash calculation/verification.

Decisions still required:
1. Approved shared/local storage location and access policy.
2. Whether the hash is computed during image registration, by a separate ingestion service, or both.
3. Whether the digest belongs on `SatelliteImageDB` or in a separate evidence/provenance record.
4. How integrity failures update evidence status and emit a shared audit event.
5. How originals are protected from overwrite at the storage layer.

## Python and dependencies

- Sandy reports Python 3.13 as the current backend/CI version.
- Seif's current local environment is Python 3.11.9.
- The backend branch has a root `requirements.txt` used by its CI workflow.
- The shared `requirements.txt` should be the team's dependency source of truth. Do not generate or overwrite it from Seif's standalone virtual environment using `pip freeze`.
- Before shared-backend integration, Seif should create a clean Python 3.13 environment and install the backend branch's requirements, then agree with Sandy on adding the security-specific dependencies.

## Security module status on Seif's local workstation

Seif has implemented standalone Python modules for:
- Argon2id password hashing and verification.
- JWT creation and validation utilities.
- Role/permission and object-scope checks.
- Streaming SHA-256 calculation and verification.
- Evidence provenance metadata validation.
- Upload filename/size/signature validation.
- Structured audit-event validation and JSON logging.

The latest local regression run reported 74 passing tests across these modules. The 74-test result is local test evidence; it does not mean these modules have been committed to this branch or integrated into the FastAPI backend.

## Integration sequence

1. Sandy's PR #2 is reviewed and merged into `main`.
2. Seif fetches and merges the updated `main` into his security branch.
3. Seif creates a clean Python 3.13 environment and installs the shared requirements.
4. Sandy and Seif agree on the User model, role representation and authentication integration point.
5. Seif integrates authentication and permission dependencies into the existing FastAPI routes; health and docs remain public only as agreed.
6. Sandy and Seif agree on the hash/provenance schema and migration before changing `SatelliteImageDB`.
7. Seif and Mohamed combine security and business events into one audit-event contract/service, with Sandy owning database persistence conventions.
8. Seif adds API-level tests for 401/403 behaviour, role permissions, object-level access and integrity events.
9. The team reviews and merges through pull requests; do not push directly to `main`.

## Branch naming discrepancy

Sandy's team guide names Seif's branch `feature/security`. The current personal branch is `feature/seif-ashraf-security`. Confirm the canonical name with Sandy before renaming or deleting anything. Preserve the current branch and its commits until that decision is made.

## Immediate open questions

- Sandy: confirm merge timing for PR #2, canonical branch name, user-model fields, route protection matrix, storage reference/access semantics, and hash ownership/schema.
- Mohamed: approve the combined audit event fields, event catalogue, redaction, retention and viewer permissions.
- Nada: provide approved image formats/data permissions and an example detection/metadata payload.
- Rana: confirm protected dashboard actions and role-to-action mapping, plus the status vocabulary used by reviewer workflows.
