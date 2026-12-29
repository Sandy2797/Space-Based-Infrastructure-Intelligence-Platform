# Backend and GIS pilot review · 29 December 2026

[Public pilot](https://space-based-infrastructure-intellig.vercel.app/) · [Candidate #47](https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/pull/47) · [Provenance contract](contracts/imagery-provenance-23l.md) · [Site register](week23k-sites.md)

The production baseline is 2a9a30e on deploy/vercel-pilot-21k. This candidate introduces an evidence display and a proposed validation module. It changes no live records, permissions, database schemas or recovery settings.

## 23I · What to keep from earlier work

Compared PR heads with the shared backend or released UI. Commit ancestry and file comparisons have different meanings. A divergent branch can still contain a useful test. The following decisions guide review and do not close any PRs.

| PR | Evidence and disposition |
| --- | --- |
| #1 | The comparison adds docs/integration_decisions.md. Keep its proposed identity decisions as history. The deployed User model takes precedence. |
| #3 | Keep the EvidenceProvenance vocabulary and status transitions for Seif's review. Its UUID evidence identifier cannot substitute for the integer satellite image foreign key. Reconcile the two through a mapping before ingestion. |
| #4, #35, #37 | #4 precedes #35 by four commits. #37 adds one commit to #35. AssetReview.tsx, assetReview.ts, assetReview.css and assetReview.test.tsx in #37 match production byte for byte. Keep Rana's branch open and retain persistent history. Reapplying #35 would restore the older draft page. |
| #5, #15 | The branches diverged. #5's extra recommendation handler overlaps the existing detection route. Retain one handler. #15 adds explicit detection CRS, quality and change-type guidance and a rated fixture. Keep coverage for both rated and unrated assets. |
| #6, #12, #13 | Preserve #6's unanswered model semantics, #12's acceptance checklist and #13's ingestion and ERD rationale. Use the API and schema below for pilot behavior. Historical setup instructions predate the public pilot. |
| #24–26, #34, #36, #38, #39 | Already included through backend or pilot ancestry. No replay. |
| #29, #31 | Report redaction shipped through #46. Do not reintroduce query-string reset tokens. |
| #42, #44 | #42 remains Seif's GIS draft. Use its streaming digest helper after review. #44 is a rehearsal only. #47 ports selected UI code and tests, leaving the security stack and synthetic environment behind. |

## 23J · Dashboard behavior

The overview counts open cases returned to the signed-in viewer across pages. A numeric zero counts as supplied. Unknown confidence stays unscored. Forecast coverage divides supplied forecasts by cases where the field was present. An explicit null counts as known absence. Omitted fields have a separate unknown count. If all fields are omitted, coverage reads Unknown. Model coverage uses supplied forecasts only. The pilot case serializer currently omits forecast, so real coverage requires a reviewed API change. The detection forecast schema currently has risk, uncertainty and window_days only.

Case details use authorized detection data for component ID, pixels, area in square metres, raw change score and threshold availability. The display omits threshold contents. Hiding a value on screen does not redact the admin detection API. Do not grant broader access to populate these fields.

## 23M · Pilot API quick reference

All application paths below use /api/v1. The deployed entry point is cloud/web.py. Production allows reads subject to route permissions and only two POST paths. A route implemented in the backend may still be blocked by the pilot.

| Method and path | Behavior |
| --- | --- |
| GET /health (root, no prefix) | Public service and database check. Expect healthy. |
| POST /auth/login and GET /auth/me | Sign in and resolve current identity. Never include tokens in demo evidence. |
| GET /cases?limit=50&offset=0 | Supports status, band, origin_category, permit_status, q and assigned_to. Maximum page size 200. Reviewers see assigned work. Analysts require a grant for the common area of both images. |
| GET /cases/{id} and /cases/{id}/history | Check case scope. Preserve permit redaction. A withheld result uses insufficient_data. Missing records do not establish a violation. |
| GET /monitoring-areas, /infrastructure-assets, /images and /detections | Admin catalog. Geometry uses EPSG:4326 longitude then latitude. Detection filters include monitoring_area_id, origin_category, confidence range and dates. |
| GET /detections/{id}, /detections/{id}/recommendation and /detections/near-asset/{asset_id} | Admin catalog gates also apply here. Reuse the existing recommendation route. |
| GET /asset-reviews/area-9 | Administrator access to verified civilian candidates and decision history. |
| POST /asset-reviews/area-9/decisions | Administrator only. Supply snapshot digest, source id, Pending/Held/Excluded status, evidence and previous revision. Expect 201 on success, 409 on stale state, 503 on unavailable storage. No import or approval through this endpoint. |

Case decisions, recompute, assignment, detection creation, access edits and password reset writes remain blocked by production middleware. Exercise them only in an isolated authorized environment.

## Database relationships

Two roles for satellite_images link a detection to the earlier and later scenes. A case has a unique detection ID. Permit history uses (case_id, attempt_no). An asset review does not create an asset.

```mermaid
erDiagram
    monitoring_areas ||--o{ satellite_images : covers
    monitoring_areas ||--o{ infrastructure_assets : contains
    satellite_images ||--o{ detections : before_image_id
    satellite_images ||--o{ detections : after_image_id
    detections ||--o| cases : opens
    users |o--o{ cases : assigned_reviewer
    cases ||--o{ case_decisions : records
    cases ||--o{ case_events : tracks
    cases ||--o{ permit_checks : attempts
    permit_source_versions |o--o{ permit_checks : informs
    permit_source_versions ||--o{ permit_records : groups
```

```mermaid
erDiagram
    monitoring_areas ||--o{ asset_source_versions : scopes
    asset_source_versions ||--o{ asset_source_decisions : reviewed
    users ||--o{ asset_source_decisions : records
    asset_source_decisions ||--o| asset_source_links : authorizes
    infrastructure_assets ||--o{ asset_source_links : traces
```

## Verification and demo checklist

| Evidence | Result or remaining gate |
| --- | --- |
| Released pilot #46 | Cloud checks verified 20 civilian sites, four private image hashes and denied anonymous imagery access. Isolated flow covered login, image read, review history, stale revisions and approval rejection. |
| Candidate 8f55ed6 | Vercel Preview passed 324 backend tests, 109 frontend tests, lint and build. Three database-specific tests skipped. |
| Candidate c97db93 | Vercel Preview passed 349 backend tests including 25 new provenance checks, 109 frontend tests, lint and build. The asset source PostGIS test and two password reset concurrency tests require isolated database infrastructure and were skipped. |
| Candidate acceptance | Check the latest #47 deployment against its commit. Require passing provenance tests, lint and build. Keep PostGIS-specific skips visible. A synthetic run cannot establish live mail, real model accuracy or production authorization for new routes. |

- [ ] Open the public root signed out. Check health, follow the guest link, move the divider and inspect a different cell. Explain that RGB differences are observations only.
- [ ] Use a designated administrator account to show private imagery, review history and empty case states. Do not change a live review for a demonstration.
- [ ] In isolated cloud tests, show an assigned reviewer, a scoped analyst and an administrator. Confirm excluded cases never affect overview totals or exports.
- [ ] Demonstrate zero and missing confidence, absent forecasts and a withheld permit result. Use only approved data or explicitly labelled synthetic fixtures.
- [ ] Before release, rerun disposable PostGIS checks, confirm the actual head and inspect the exact diff. Coordinate Seif's roles, Mohamed's audit events, Nada's imagery and Rana's UI acceptance.
- [ ] Record the reviewed SHA, deployment ID and results. After an authorized deployment verify the production alias, health and guest path again. Roll back to the previous verified deployment if necessary. No database downgrade is needed for this candidate.
