# Backend API Reference

**API version:** 0.1.0  
**Base URL** — Use the approved HTTPS origin for the selected deployment.
**API prefix:** `/api/v1`

These paths describe the shared backend. The cloud pilot serves the frontend at the root and limits writes. See [cloud rehearsal](CLOUD_REHEARSAL.md) before testing. Backend deployments may expose `/docs` and `/openapi.json`.

## 1. General endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Project status |
| GET | `/health` | Basic application health response |

## 2. Monitoring areas

Base path: `/api/v1/monitoring-areas`

| Method | Endpoint | Description |
|---|---|---|
| POST | `/` | Create a monitoring area |
| GET | `/` | List monitoring areas |
| GET | `/{area_id}` | Retrieve one monitoring area |

Create request:

```json
{
  "name": "Cairo Monitoring Zone",
  "crs": "EPSG:4326",
  "geometry": {
    "type": "Polygon",
    "coordinates": [[[31.0, 30.0], [31.1, 30.0], [31.1, 30.1], [31.0, 30.1], [31.0, 30.0]]]
  }
}
```

The geometry must be a valid, non-empty Polygon or MultiPolygon. Input geometry is transformed to the backend storage CRS, EPSG:4326. GeoJSON coordinate order is longitude, latitude.

## 3. Infrastructure assets

Base path: `/api/v1/infrastructure-assets`

| Method | Endpoint | Description |
|---|---|---|
| POST | `/` | Register an asset |
| GET | `/` | List assets; supports `monitoring_area_id`, `asset_type`, and `bbox` filters |
| GET | `/{asset_id}` | Retrieve one asset |

Create request:

```json
{
  "monitoring_area_id": 1,
  "asset_name": "Main Building",
  "asset_type": "building",
  "crs": "EPSG:4326",
  "location": {"type": "Point", "coordinates": [31.05, 30.05]}
}
```

Supported geometry types: Point, MultiPoint, LineString, MultiLineString, Polygon, and MultiPolygon. Geometry is validated, transformed to EPSG:4326, and must be completely covered by the selected monitoring area. The request CRS is used for transformation; the current asset model stores the normalized geometry, not a separate original-source-CRS field.

Omit `criticality` or send JSON `null` when no rating is known. The API stores and returns null. A known rating must be a JSON integer from 1 to 5, where 5 is most critical. Strings, booleans, floating-point values and out-of-range scores return 422. Use 2D coordinates.

The create endpoint returns 409 if the same area already contains an asset with matching name, type and topologically equal geometry after transformation to EPSG:4326. Name and type comparison uses Unicode NFC, case folding and collapsed whitespace. The original record remains unchanged even if the new score differs. Nearby points, renamed sites, distinct facilities on one campus and coordinates affected by rounding need separate source review. This check does not establish source identity or import approval.

PostgreSQL creates through this endpoint lock the monitoring area until commit under the default READ COMMITTED isolation level. Direct database writes and parallel SQLite writers have no such guarantee. Run `python scripts/verify_asset_postgis.py` from the project root to exercise simultaneous registrations in an isolated container using the image from `space-infra-postgis`.

The `bbox` query format is `west,south,east,north` in EPSG:4326. Bounds must be finite and geographically valid.

## 4. Satellite images

Base path: `/api/v1/images`

| Method | Endpoint | Description |
|---|---|---|
| POST | `/` | Register image metadata |
| GET | `/` | List registered images |
| GET | `/{image_id}` | Retrieve one image |

Create request:

```json
{
  "monitoring_area_id": 1,
  "provider": "synthetic_test_data",
  "file_reference": "samples/image_before.tif",
  "acquired_at": "2026-11-01T10:00:00Z",
  "crs": "EPSG:4326",
  "width": 1024,
  "height": 1024,
  "band_count": 3
}
```

The monitoring area must exist. Provider, file reference, and CRS must be non-empty. Acquisition time must be timezone-aware and is normalized to UTC. Width, height, and band count must be positive.

`file_reference` is a storage key or URI that must stay unique and resolvable. A shared storage location is not agreed yet.

**Important:** This endpoint registers metadata and a file reference. It does not upload a raster. Rasterio metadata extraction is available through the backend service `prepare_image_registration(file_path, monitoring_area_id, provider, acquired_at)`; callers must supply a locally accessible raster path to that service.

## 5. Detections

Base path: `/api/v1/detections`

| Method | Endpoint | Description |
|---|---|---|
| POST | `/` | Validate and persist a detection |
| GET | `/` | List detections with filters |
| GET | `/near-asset/{asset_id}` | Find detections within a radius of an asset |

Current create request shape:

```json
{
  "before_image_id": 1,
  "after_image_id": 2,
  "observed_at": "2026-11-20T10:00:00Z",
  "geometry": {"type": "Polygon", "coordinates": [[[31.02, 30.02], [31.03, 30.02], [31.03, 30.03], [31.02, 30.03], [31.02, 30.02]]]},
  "component_id": 8,
  "origin_category": "uncertain",
  "confidence": null,
  "change_score": 0.82,
  "threshold": {"value": 0.4},
  "pixel_count": 120,
  "area_m2": 12000,
  "evidence_quality": {"image_quality": "acceptable", "alignment": "checked"},
  "quality_flags": [],
  "mask_reference": "approved-storage-reference",
  "model_version": "image-differencing-baseline-v1.0.0"
}
```

Geometry supports Point, Polygon, and MultiPolygon. Coordinates must be longitude, latitude in EPSG:4326. The optional `crs` field accepts only `EPSG:4326`; any other value returns 422, so projected coordinates must be converted before sending. `quality_level` (`good`, `fair`, `poor`, `unknown`) defaults to `unknown`. `change_type` is optional; a Bare-to-Built transition alone is not confirmed construction. The before and after image IDs must be different, exist, belong to the same monitoring area, have chronologically ordered acquisition times, and have matching CRS strings. `observed_at` must include timezone information. Detection geometry is transformed to EPSG:4326 and must be covered by the monitoring-area geometry.

The category is `human_made`, `natural`, or `uncertain`. Confidence is optional and, when supplied, must be between 0 and 1. The API retains optional component, change-score, threshold, pixel-count, area, evidence-quality, quality-flag, and mask-reference metadata. Model version is required.

List filters:
- `monitoring_area_id`
- `origin_category`
- `min_confidence` and `max_confidence` (each from 0 to 1; minimum cannot exceed maximum)
- `start_date` and `end_date` (UTC calendar dates; both endpoints inclusive)

Nearby query:
`GET /api/v1/detections/near-asset/1?radius_m=500`

The radius must be greater than zero and at most 100,000 metres. PostgreSQL uses PostGIS geography distance; SQLite tests use a local metric projection. Results are restricted to the asset's monitoring area.

### Detection recommendation

| Method | Endpoint | Description |
|---|---|---|
| GET | `/{detection_id}/recommendation` | Retrieve the scoped case recommendation or calculate an anonymous preview. |

Example:

`GET /api/v1/detections/{detection_id}/recommendation`

With a valid session the API resolves the linked case, checks scope and returns its case recommendation. A request without an Authorization header takes the separate preview path, which recalculates from detection and asset context without reading stored permit results. A supplied invalid credential returns 401. Do not use the anonymous response to verify a saved decision. See [known issues](KNOWN_ISSUES.md).

### Stateless NBVE evaluation

| Method | Endpoint | Description |
|---|---|---|
| POST | `/api/v1/nbve/evaluate` | Evaluate NBVE inputs supplied in the request body. |

This endpoint evaluates the supplied inputs directly; it does not require a stored detection ID. See the NBVE schema and examples in the integration handover documentation.

## Verification cases

Only an administrator may create a detection. Each new detection creates a case with a stored recommendation. Case routes require sign-in. Analysts see granted areas and reviewers see assigned cases. Administrators manage assignments.

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/detections/{detection_id}` | Retrieve one detection |
| GET | `/api/v1/cases` | List cases. Filters: `status`, `band`, `origin_category`, `permit_status`, `q`, `assigned_to` (`me`, `unassigned` or a reviewer ID), `limit`, `offset` |
| GET | `/api/v1/cases/{case_id}` | Retrieve one case |
| POST | `/api/v1/cases/{case_id}/decision` | Record `choose_action`, `confirm_change` or `dismiss` |
| POST | `/api/v1/cases/{case_id}/recompute` | Run the engine again on current data and store the result |
| PATCH | `/api/v1/cases/{case_id}/assignment` | Body `{"reviewer_id": "..."}` assigns or reassigns, `{"reviewer_id": null}` removes. The target must be an active reviewer, otherwise 422 |
| GET | `/api/v1/users?role=reviewer` | Active reviewers for the assignment dropdown (id and name only) |
| GET | `/api/v1/cases/{case_id}/history` | Creation, assignment changes, decisions and recomputations, oldest first |

A decision on a case in a status that does not allow it returns 409.

Recompute returns 409 for confirmed, dismissed and closed cases. It keeps the review status unless the case gains or loses the information needed for a ranking, and the previous recommendation is kept in the history.

Integration notes

- Employee invitation and self-service activation flows are not implemented yet; account creation remains an administrative/integration task.
- Persistent audit-log storage is pending the shared audit migration; security events are currently emitted as structured logs.
- The [permit service](permit-service.md) can return a stored check timestamp. Ordinary responses must omit restricted references and permit geometry. Stale results need a new check.
- `nearest_asset` is the highest-impact asset within 1000 m, which is not always the closest one.
- The engine reads the detection's `quality_level` field, not `evidence_quality.quality_level`.

Handle legacy detections missing a case through a separately reviewed backfill.


## 6. Authentication and account management

Base path: `/api/v1/auth`

| Method | Endpoint | Access | Description |
|---|---|---|---|
| POST | `/login` | Public | Authenticate an active account |
| POST | `/password-reset/request` | Public | Request a reset link using a generic response |
| POST | `/password-reset/confirm` | Reset token | Consume a single-use reset token |
| POST | `/password/change` | Authenticated | Change the current user's password |
| GET | `/me` | Authenticated | Return the current user's profile |

Password change request:

```json
{
  "current_password": "current password",
  "new_password": "a new password with at least 16 characters"
}
```

A successful password change increments the account's `token_version`, invalidating all previously issued access tokens. The user must sign in again. Incorrect current passwords return 400; reusing the current password returns 422.

Base path: `/api/v1/users`

| Method | Endpoint | Access | Description |
|---|---|---|---|
| GET | `/?role=reviewer` | Admin | List active reviewers for case assignment |
| GET | `/directory` | Admin | List accounts, optionally filtered by `role` and `account_status`; supports `limit` (1–200) and `offset` |
| PATCH | `/{user_id}/status` | Admin | Activate, deactivate, suspend, or reactivate an account |
| PATCH | `/{user_id}/role` | Admin | Change an account role |

Status update request:

```json
{ "status": "suspended" }
```

Allowed statuses: `active`, `inactive`, `suspended`. Role updates accept `admin`, `analyst`, or `reviewer`. Status and role changes increment `token_version`, immediately invalidating existing sessions. Administrators cannot change their own role or account status. Account directory responses never expose password hashes or access tokens.

## 7. Responses and errors

| Status | Meaning |
|---|---|
| 200 | Successful retrieval |
| 201 | Resource created |
| 401 | Missing or invalid credentials on a protected route |
| 403 | Action denied |
| 404 | Missing resource or case outside the caller’s scope |
| 409 | Case state conflicts with the requested action |
| 422 | Request validation or business-rule validation failed |

FastAPI/Pydantic request validation errors also return 422.

## 8. Spatial and evidence conventions

- Geometry storage CRS: EPSG:4326.
- GeoJSON positions use longitude, latitude.
- PostgreSQL uses PostGIS geometry; SQLite uses JSON geometry for tests/development.
- Original raster files are not modified by metadata extraction.
- A missing confidence value remains null; it must not be replaced with an invented score.
- A missing permit record must not be interpreted as proof of illegal activity.
- Predictions and recommendations are decision support and require authorized human review.

## 9. Current limitations

- Check each resource for supported edits. Case assignment and account status changes have dedicated routes.
- Image metadata registration is separate from raster upload and production object storage.
- See `docs/KNOWN_ISSUES.md` for the full list of gaps and open decisions.
- Cases and the user directory support limit and offset.
