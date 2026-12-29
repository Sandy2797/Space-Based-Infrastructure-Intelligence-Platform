# Integration Decisions (v0.1, PROPOSED)

**Owner:** Sandy (Backend/GIS, integration coordinator)
**Status:** Every decision below is *proposed* until the named reviewer replies. Change a decision only through a new version of this file.

## 1. Shared User model and roles

| Field | Type | Notes |
| --- | --- | --- |
| user_id | UUID, PK | |
| email | text, unique | |
| password_hash | text | Argon2id (Seif's utility) |
| role | enum | `admin`, `analyst`, `reviewer` |
| status | enum | `active`, `disabled`, `locked` |
| created_at / updated_at | timestamptz | UTC, ISO 8601 |

- Role enum lives in one place: `app/models/` (backend). Seif's RBAC imports it; no duplicate enum.
- **Reviewer: Seif.** Open: final role-permission matrix (Seif drafts, all approve).

## 2. Refresh tokens and sessions

- Access token: short-lived JWT (Seif's validation code).
- Refresh token: opaque random value, **stored hashed** in a `user_sessions` table (session_id, user_id, token_hash, issued_at, expires_at, revoked_at, user_agent).
- Rotate on every refresh; revoke on logout, password change or user disable.
- **Reviewer: Seif.**

## 3. Migration ownership

- Sandy owns the migration chain (single tool, single linear history). Other members send schema change requests via GitHub Issue, not direct migrations.
- Seif supplies the `users`, `user_sessions` and `audit_events` table definitions; Sandy merges them into the chain.

## 4. Authentication integration points

- `POST /auth/login`, `POST /auth/refresh`, `POST /auth/logout`.
- One FastAPI dependency (`get_current_user`) plus a `require_role(...)` / permission dependency, provided by Seif, applied by Sandy to protected routes.
- Error contract: `401` = missing/invalid/expired token; `403` = authenticated but not permitted. Body: `{ "error": "<code>", "message": "<text>" }`.
- Protected-route list: Sandy drafts from the endpoint inventory; **Rana** confirms which dashboard actions need which role.

## 5. Evidence flow (to confirm)

upload → validation (Seif) → storage + SHA-256 + provenance (Seif) → image record (Sandy) → AI detection (Nada) → verification case (Rana) → feedback → audit (Mohamed)

- Image files are referenced by storage path/object key; the hash is stored on the image record.
- **Reviewer: Nada** (hash/provenance link to detections, quality and uncertainty fields).

## 6. Audit (waiting on Mohamed)

Need from Mohamed: event types and required fields, which actions emit events, redaction rules, storage location, retention, role access to audit records.

## 7. Open items

| # | Item | Owner | Needed by |
| --- | --- | --- | --- |
| 1 | Python version for everyone (Seif is on 3.13) | Sandy decides, all confirm | before PR #3 rebase |
| 2 | Review of PR #2 | one teammate | before merge |
| 3 | Role-permission matrix | Seif drafts | integration week 1 |
| 4 | Audit schema and retention | Mohamed | integration week 1 |
| 5 | Detection and evidence payload sample | Nada | integration week 1 |
| 6 | Protected dashboard actions, 401/403 handling | Rana | integration week 1 |

## 8. Merge order

1. PR #2 (backend/GIS) reviewed and merged.
2. Seif rebases PR #3 on latest `main`, reruns tests, gets review, merges.
3. Audit adapter (Mohamed), then Nada's detection endpoint, then Rana's dashboard login/roles.
