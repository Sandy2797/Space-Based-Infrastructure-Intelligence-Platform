# Backend and GIS verification — 20 December 2026

**Result:** Both legacy detections now have review cases. The authenticated review workflow passed against local PostgreSQL. After rollback, both cases remained unassigned and ready for review.

| Scope | Verified environment |
| --- | --- |
| Source | [Commit f881bbe](https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/commit/f881bbe) on `feature/backend-assignment` |
| Database | PostgreSQL 17.12 with PostGIS 3.7 in Docker |
| API | FastAPI TestClient with a shared PostgreSQL transaction |
| Evidence | Local PowerShell, Alembic, pytest, SQL and API test output |

## Migration and spatial data

A custom-format backup restored successfully to a temporary database at revision `085ea6243c38`. The upgrade was rehearsed there before applying the same seven migrations to the development database. Both reached `b9e4f1a2c6d8`. Alembic detected no pending upgrade operations. The temporary database was removed and the pre-upgrade backup retained.

| Table | Before | Rehearsal | After upgrade |
| --- | ---: | ---: | ---: |
| Monitoring areas | 2 | 2 | 2 |
| Satellite images | 2 | 2 | 2 |
| Infrastructure assets | 1 | 1 | 1 |
| Detections | 2 | 2 | 2 |

Counts matched across all three checks. The comparison did not cover every field value.

PostGIS reported SRID 4326 for area geometry, asset location, detection geometry and detection footprint. The two monitoring polygons were valid and nonempty. The asset point and both detection points were valid. Both detections were nonempty and covered by their monitoring area. Each image pair shared an area and CRS and had the correct acquisition order. Pixel alignment remains unverified.

## Case backfill

The two existing detections had no cases after migration. A read-only preview ran the case service and left zero cases. A separate committed run created two cases and skipped zero. A left join found zero detections without a case.

Both records had confidence 0.87 and human-made origin. Image quality was unknown. Change type, footprint, area and asset criticality were missing. The draft engine `nbve-0.1-draft` flagged unknown quality, size, criticality and change type, plus missing forecast context. Both cases returned `ready_for_review`, priority 0.29 (low), permit status `insufficient_data`, and A1 followed by A3. Neither result confirms construction or a permit violation.

## Authenticated workflow

The full automated suite passed 181 tests in 13.63 seconds. A focused rerun passed 32 tests in 3.54 seconds. The focused tests are part of the full suite.

| PostgreSQL test | Observed result |
| --- | --- |
| Temporary admin, analyst and reviewer login and identity checks | HTTP 200 for all three roles |
| Anonymous case list | HTTP 401 |
| Admin reads both cases and analyst reads one | HTTP 200 |
| Reviewer reads a case before assignment | HTTP 404 |
| Admin assigns the first case | HTTP 200 |
| Reviewer reads assigned and unassigned cases | HTTP 200 and 404 respectively |
| Reviewer selects A1 | HTTP 200 and `awaiting_verification` |
| Reviewer reads history | Creation, assignment and decision appeared in order. Admin and reviewer actor IDs matched. |

The test used one outer transaction with per-request savepoints. After rollback, SQL showed zero users, zero decisions and zero stored case events. The two previously committed cases remained unassigned in `ready_for_review`. The test did not establish durable security audit storage.

## Remaining verification

- Run the live dashboard against the API with an approved image pair and real model output.
- Verify image alignment and compare stored detection fields with the source payload.
- Repeat access checks after integrating monitoring-area permissions. This run covered reviewer assignment on the stated commit.
- Verify persistent security audit storage separately from case history.
