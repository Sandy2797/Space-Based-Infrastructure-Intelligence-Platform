# Phase Two — Integration Readiness and Execution Plan

**Status:** Working plan; not an approval to merge or a claim that integration is complete.  
**Prepared from:** Current repository state and the individual implementation guides.  
**Backend/GIS owner:** Sandy.

## 1. Current repository baseline (checked 2026-12-09)

| Pull request | Current purpose | Current state | Integration note |
|---|---|---|---|
| #2 | Backend & GIS foundation | Open, not merged | Base for shared backend integration; CI check passed, but no human review is recorded. |
| #3 | Trusted data and access-control foundation | Open, not merged | Must be reviewed against the shared backend models before rebase/merge. |
| #4 | NBVE dashboard | Open, not merged | Targets `feature/ai-integration`; do not retarget without team agreement. |
| #5 | NBVE engine | Open, not merged | Targets `feature/ai-integration`; confirm API/schema compatibility before integration. |
| #6 | AI/backend contract documentation | Open draft | Documentation draft only; not an approved contract. |

PR #2's Python 3.13 test workflow completed successfully on its current head. The PR has no recorded human review at the time of this check. A green test check does not replace code review or a clean-database migration test.

## 2. Backend review findings from PR #2

### Existing foundation
- FastAPI application and versioned routers for monitoring areas, infrastructure assets, images, and detections.
- SQLAlchemy shared Base/session dependency and Alembic migrations.
- PostgreSQL/PostGIS storage with SQLite used for isolated tests.
- Rasterio metadata reader and image-registration preparation helper.
- Detection schema accepts Point, Polygon, and MultiPolygon; confidence may be null; category is human_made, natural, or uncertain.
- Geometry storage/API convention is EPSG:4326 with GeoJSON coordinate order longitude, latitude.

### Blocking or unresolved integration items
1. **Detection source CRS is ambiguous.** The detection request has no source-CRS field and the detection endpoint passes geometry to storage using the EPSG:4326 default. This is unsafe if Nada supplies coordinates in a projected raster CRS. Nada and Sandy must agree whether AI geometries are already WGS84 or carry an explicit source CRS before real AI payloads are accepted.
2. **Image registration is metadata-only.** `POST /api/v1/images` registers metadata and a file reference; it does not upload or store raster bytes. The helper reads a local path but is not exposed as an API upload workflow. A production storage reference policy and authorized storage location are still needed.
3. **Persistent image provenance is incomplete.** The current satellite-image model does not persist a SHA-256 checksum or a full provenance record. Original-image hash and derived-artifact hash must remain distinct.
4. **AI artifacts are not uploaded by the detection API.** Masks/GeoJSON/CSV must be held in approved external storage and referenced, or a separate validated upload workflow must be designed. No agreed file-size or format limits are present.
5. **Authentication and authorization are not integrated into these routes.** Seif's security foundation is a separate PR and does not yet mean protected routes are wired to the shared database User model.
6. **Verification-case and dashboard endpoints are absent from the current backend API reference.** Rana's dashboard expects case list/detail/decision and image preview routes; these need a versioned contract and implementation sequence.
7. **Permit, feedback, and persistent audit models/services are not yet integrated.** Do not create parallel models/services in the security or NBVE branches.
8. **Asset criticality is not in the current asset model.** Rana requested a 1–5 field. Add it only after Rana confirms scale direction, nullable/default behavior, source, and treatment of unknown values.
9. **Geometry representation must be settled once.** The current backend supports Point/Polygon/MultiPolygon in `geometry`; Seif's proposal describes Point `geometry` plus a separate Polygon `footprint`. Nada's actual component geometry and Rana's map needs must determine the agreed v1 contract before a migration changes it.

## 3. Decisions required before integration

| Decision | Owner(s) | Current status |
|---|---|---|
| Python version | Sandy + team | PR #2 CI uses Python 3.13; confirm this as team standard. |
| Detection geometry and source CRS | Sandy + Nada + Rana + Seif | Pending agreement. |
| Confidence, evidence-quality and NoData semantics | Nada + Rana | Pending agreement; preserve null/uncertain and do not silently convert NoData (255). |
| Original image storage and hash/provenance fields | Sandy + Seif | Pending storage/security design. |
| Login response, shared User fields, access-token lifetime and protected route inventory | Sandy + Seif + Rana | Pending agreement. |
| V1 case assignment/history policy | Sandy + Rana + Seif | Proposed no assignments in v1; any reviewer can access/decide all cases; v2 assigned-only. Confirm. |
| Asset criticality scale and missing-value behavior | Rana + Sandy | Pending definition and approval. |
| Audit event vocabulary, persistence, retention and redaction | Sandy + Mohamed + Seif | Pending agreement. |
| Dashboard case/decision/image-preview APIs | Sandy + Rana | Pending contract. |

## 4. Safe integration order

1. Review PR #2 and resolve the source-CRS and migration questions. Do not merge solely because CI is green.
2. After PR #2 is reviewed and merged, ask Seif to rebase PR #3 onto the updated main branch. Resolve shared-file conflicts deliberately and rerun backend plus security checks.
3. Freeze the AI detection payload with Nada; implement only after geometry, CRS, confidence, quality flags, model version and artifact-reference semantics are confirmed.
4. Freeze the NBVE request/response and case lifecycle with Rana. Sandy owns persistence and API contracts; Rana owns recommendation/scoring logic.
5. Agree audit events with Mohamed and connect security, reviewer decisions and feedback to one persistent audit service.
6. Implement the dashboard-facing case, decision and preview endpoints after their request/response and role rules are approved.
7. Run one end-to-end scenario using clearly labelled mock data first, then approved imagery and authorized records when available.

## 5. Acceptance checks

- [ ] PR #2 has human code review and migration validation from a clean PostgreSQL/PostGIS database.
- [ ] Shared models, DB Base/session, migrations and audit service are not duplicated.
- [ ] AI geometry coordinates have an explicit, tested CRS contract.
- [ ] Original imagery remains immutable; hash/provenance is persisted and auditable.
- [ ] Image/artifact storage references point only to approved storage; upload limits and validation are documented.
- [ ] Authenticated API routes load role/status from the authoritative User record.
- [ ] Permit absence is represented as unverified/no-record, never as proof of illegality.
- [ ] NBVE outputs are explainable and handle missing inputs safely.
- [ ] Reviewer decisions remain human actions; no automatic legal finding or inspection dispatch.
- [ ] Dashboard displays uncertainty and clearly labels mock data.
- [ ] End-to-end tests cover success, missing data, invalid geometry/CRS, role restrictions and audit records.

## 6. Required handovers

**Nada → Sandy:** example detection payload; geometry type; coordinate CRS; confidence calibration/nullable semantics; evidence-quality schema including NoData representation; model version; artifact formats and storage-reference requirements.

**Rana → Sandy:** approved NBVE input/output JSON; case statuses; decision payload; asset criticality meaning (1–5); dashboard endpoint list; role-based behavior.

**Seif → Sandy:** shared User/auth integration contract; protected-route inventory; object-scope policy; hash/provenance fields; audit-service integration plan. Do not add a second Base, User, DB session, image or audit model.

**Mohamed → Sandy:** audit event names/fields, actor and target identifiers, retention/redaction rules, reviewer feedback/decision statuses and evaluation scenarios.

## 7. Local checks Sandy must run

The GitHub workflow can run Python tests, but it does not prove the local PostGIS database, actual satellite data, or private storage configuration works. Before merge, run the repository's documented checks locally:

```powershell
python --version
python -m pip check
python -m pytest -q
python -m alembic upgrade head
python -m alembic current
python scripts/postgis_integration_check.py
```

Use a disposable/clean test database for migration validation. Never point migration tests at production data. Do not commit `.env`, credentials, restricted imagery, permit records, model checkpoints or large raw datasets.


## 8. Cross-PR contract reconciliation (checked 2026-12-09)

The following items are recorded from the current PR #3 security handover/discussion, PR #5 NBVE review, and PR #6 coordination discussion. They are **implementation proposals and review findings, not owner-approved final contracts**. Keep them provisional until the named owners confirm them.

### Authentication and API response proposal
- Use FastAPI's standard error response shape `{"detail":"..."}`; do not carry forward the older `{"error":"...","message":"..."}` draft.
- Include a display name / `full_name` on the shared User record and return it as `name` from login and `/auth/me`.
- V1 proposal: short-lived access token only, 900-second (15-minute) lifetime; no refresh-session endpoint in v1. Refresh sessions and logout revocation are deferred to v2. This is a proposal pending Sandy, Seif and Rana approval, not a claim that revocation exists.
- Use one authoritative User model, one DB Base/session and one audit persistence service. Security helpers must integrate with these rather than creating parallel application models.

### Case, permit and asset semantics
- Keep reviewer assignment out of v1 if the team confirms the current proposal that any reviewer can access and decide all cases; defer assigned-only access to v2. Record the final decision with Sandy, Rana and Seif.
- Unknown `human_made` change type is not evidence that a permit check is irrelevant. Represent it as `insufficient_data` / needs-more-information (or an explicit missing-input state). Use `not_applicable` only when the known origin/change type is outside permit scope.
- Do not return `no_record` unless an actual permit lookup completed successfully and found no record. Until a permit integration exists, preserve the permit input as unknown/unavailable.
- Distinguish a successful asset lookup that found no nearby asset from an asset dataset that is missing, unavailable or not loaded. The no-nearby-asset baseline is valid only after a successful lookup; unavailable coverage must not silently lower impact.

### Geometry and evidence semantics
- Do not conflate Nada's exploratory Dynamic World transition-quality distribution (`quality_0_pct` … `quality_255_pct`) with Rana's proposed image-quality category (`good/fair/poor/unknown`) and cloud/alignment metadata. Preserve them as distinct concepts until Nada approves the mapping.
- PR #5 review proposes retaining Point `geometry` for map markers and adding nullable Polygon `footprint` for the detected area, deriving the Point from the footprint centroid where needed. This differs from the current backend's Point/Polygon/MultiPolygon `geometry` union. Do not change schema or migrate until Sandy, Nada and Rana approve one v1 contract.
- Preserve the AI evidence fields and their meanings (including `change_score`, `threshold`, `threshold_method`, `pixel_count`, `area_m2`, `mask_reference`, model version and quality flags); do not silently drop or reinterpret them while assembling case responses.
- Continue to distinguish original-image SHA-256 from derived-artifact hashes. Persisted provenance and the approved object-storage reference remain unresolved.

### PR dependency graph — current review guardrails
- PR #2 targets `main` and is currently reported mergeable with its backend Python 3.13 check previously passing; human review and clean-database migration validation remain required.
- PR #3 is a standalone security foundation. Its reported test results do not demonstrate shared User/session, protected-route, evidence-provenance or persistent-audit integration.
- PR #4 and PR #5 target `feature/ai-integration`; PR #4's branch name is `feature/nbve-dashboad` (spelling as currently published). PR #6 is a draft targeting `main`. Their branch ancestry and intended stacking order must be agreed before retargeting or rebasing.
- PR #13 contains backend/GIS documentation corrections and targets the backend feature branch; it is separate from the local uncommitted working-tree changes.
- Do not merge, retarget, rebase or force-push dependent team branches as a substitute for resolving the ownership and contract decisions above.

### Owner confirmation required to close these decisions
- **Nada:** approve source CRS/coordinate convention, footprint geometry, AI quality fields and NoData handling, representative detection payload and artifact semantics.
- **Rana:** approve case states/decision payload, reviewer access policy, geometry needed by the map, image-quality fields and asset criticality/lookup behavior.
- **Seif:** approve shared User/auth integration, 900-second access-token proposal, v1/v2 session boundary, role/object-scope rules and provenance integration.
- **Mohamed:** approve audit event names and fields, actor/target identifiers, redaction, retention, visibility and feedback/decision event coverage.
- **Sandy:** approve shared schema/migration and storage boundaries, API response conventions, CRS validation, and final integration sequence.

These confirmations are external dependencies; do not mark the corresponding acceptance checks complete based on this document alone.
