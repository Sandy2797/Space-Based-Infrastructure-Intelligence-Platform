# Backend and GIS database architecture

Schema snapshot for [PR #21](https://github.com/Sandy2797/Space-Based-Infrastructure-Intelligence-Platform/pull/21) against `feature/backend-assignment` at `f881bbe`. The base has eight application tables. Revision `c6a9d83f421e` adds the ninth. This guide describes the proposed schema, independent of deployment status.

## Entity relationships

Each edge names the referencing column. A circle marks an optional relationship. The primary key on the grants table spans both the analyst and the area.

```mermaid
erDiagram
    monitoring_areas ||--o{ infrastructure_assets : "monitoring_area_id"
    monitoring_areas ||--o{ satellite_images : "monitoring_area_id"
    users ||--o{ user_monitoring_area_access : "granted_by_id"
    monitoring_areas ||--o{ user_monitoring_area_access : "monitoring_area_id"
    users ||--o{ user_monitoring_area_access : "user_id"
    satellite_images ||--o{ detections : "after_image_id"
    satellite_images ||--o{ detections : "before_image_id"
    users |o--o{ cases : "assigned_reviewer_id"
    detections ||--o| cases : "detection_id"
    cases ||--o{ case_decisions : "case_id"
    users |o--o{ case_decisions : "reviewer_id"
    users |o--o{ case_events : "actor_id"
    cases ||--o{ case_events : "case_id"
```

## Application behavior

### The case lifecycle

The API writes the detection and case in one transaction. A unique detection_id prevents duplicate cases. Older detections may have no case because the case migration has no backfill.

### Analyst and reviewer visibility

PR #21 checks the stored image pair before filtering and paging case lists. Out-of-scope IDs return 404. Analysts can recompute visible cases. They receive 403 for a decision on a visible case.

### Grant lifecycle

An admin grants access to an active analyst. The server supplies granted_by_id. Revoking deletes the row. Suspension blocks login but retains grants. Review grants before role changes or reactivation.

### Historical attribution

Authenticated decisions record the current user. Legacy reviewer IDs and historical or system actors can be null. Case events describe workflow history. Durable security audit storage is still pending.

### Evidence and assets

Keep uncalibrated confidence null and quality_level unknown until assessed. Asset creation requires criticality from 1 to 5. The database permits null for older assets. nearest_asset stores JSON, with no asset foreign key.

### Deletion and rollback

Deleting a detection cascades to its case. Existing decisions or events can block that deletion through RESTRICT. Downgrading PR #21 drops grants. Revision 085ea6243c38 blocks rollback for non-point geometry or null confidence.

### Admin access changes

Send `PATCH /api/v1/monitoring-areas/{area_id}/access/{user_id}` with `{"active": true}` or `{"active": false}`. A repeated request returns `changed=false`. Grants start empty. See [the rollout notes](analyst-area-access.md). This policy covers cases. Image, detection and permit endpoints require their own permission checks.

### Check historical coverage

Run this read-only query on a database with the cases migration applied. A nonzero count warrants review before comparing detection and case totals.

```sql
SELECT count(*) AS detections_without_cases
FROM detections AS d
WHERE NOT EXISTS (SELECT 1 FROM cases AS c WHERE c.detection_id = d.id);
```

## Data dictionary

Types come from SQLAlchemy compiled for PostgreSQL. PK means primary key. UQ marks a unique column. All three geometry indexes use GiST. The optional footprint has no dedicated spatial index. Database deletion rules appear alongside the foreign keys.

### `monitoring_areas`

| Column | PostgreSQL type | Nullable | Keys and parent deletion |
|---|---|---|---|
| `id` | `INTEGER` | No | PK |
| `name` | `VARCHAR(120)` | No |  |
| `crs` | `VARCHAR(50)` | No |  |
| `geometry` | `geometry(GEOMETRY,4326)` | No |  |

- GiST index `idx_monitoring_areas_geometry_gist` on `geometry`

### `users`

| Column | PostgreSQL type | Nullable | Keys and parent deletion |
|---|---|---|---|
| `id` | `VARCHAR(36)` | No | PK |
| `email` | `VARCHAR(254)` | No | UQ |
| `hashed_password` | `VARCHAR(255)` | No |  |
| `full_name` | `VARCHAR(120)` | Yes |  |
| `role` | `VARCHAR(20)` | No |  |
| `status` | `VARCHAR(20)` | No |  |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | No |  |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | No |  |

- Check `email = lower(email)`
- Check `role IN ('admin', 'analyst', 'reviewer')`
- Check `status IN ('active', 'inactive', 'suspended')`

### `infrastructure_assets`

| Column | PostgreSQL type | Nullable | Keys and parent deletion |
|---|---|---|---|
| `id` | `INTEGER` | No | PK |
| `monitoring_area_id` | `INTEGER` | No | FK to `monitoring_areas.id` · RESTRICT |
| `asset_name` | `VARCHAR(120)` | No |  |
| `asset_type` | `VARCHAR(80)` | No |  |
| `criticality` | `INTEGER` | Yes |  |
| `location` | `geometry(GEOMETRY,4326)` | No |  |

- Check `criticality IS NULL OR criticality BETWEEN 1 AND 5`
- Index `ix_infrastructure_assets_monitoring_area_id` on `monitoring_area_id`
- GiST index `idx_infrastructure_assets_location_gist` on `location`

### `satellite_images`

| Column | PostgreSQL type | Nullable | Keys and parent deletion |
|---|---|---|---|
| `id` | `INTEGER` | No | PK |
| `monitoring_area_id` | `INTEGER` | No | FK to `monitoring_areas.id` · RESTRICT |
| `provider` | `VARCHAR(120)` | No |  |
| `file_reference` | `VARCHAR(512)` | No |  |
| `acquired_at` | `TIMESTAMP WITH TIME ZONE` | No |  |
| `crs` | `VARCHAR(120)` | No |  |
| `width` | `INTEGER` | No |  |
| `height` | `INTEGER` | No |  |
| `band_count` | `INTEGER` | No |  |

- Index `ix_satellite_images_monitoring_area_id` on `monitoring_area_id`

### `user_monitoring_area_access`

| Column | PostgreSQL type | Nullable | Keys and parent deletion |
|---|---|---|---|
| `user_id` | `VARCHAR(36)` | No | PK, FK to `users.id` · NO ACTION |
| `monitoring_area_id` | `INTEGER` | No | PK, FK to `monitoring_areas.id` · NO ACTION |
| `granted_by_id` | `VARCHAR(36)` | No | FK to `users.id` · NO ACTION |
| `granted_at` | `TIMESTAMP WITH TIME ZONE` | No |  |

- Index `ix_area_access_area_user` on `monitoring_area_id,user_id`

### `detections`

| Column | PostgreSQL type | Nullable | Keys and parent deletion |
|---|---|---|---|
| `id` | `VARCHAR(36)` | No | PK |
| `before_image_id` | `INTEGER` | No | FK to `satellite_images.id` · NO ACTION |
| `after_image_id` | `INTEGER` | No | FK to `satellite_images.id` · NO ACTION |
| `observed_at` | `TIMESTAMP WITH TIME ZONE` | No |  |
| `component_id` | `INTEGER` | Yes |  |
| `geometry` | `geometry(GEOMETRY,4326)` | No |  |
| `footprint` | `geometry(POLYGON,4326)` | Yes |  |
| `forecast` | `JSON` | Yes |  |
| `origin_category` | `VARCHAR(30)` | No |  |
| `quality_level` | `VARCHAR(20)` | No |  |
| `change_type` | `VARCHAR(30)` | Yes |  |
| `confidence` | `FLOAT` | Yes |  |
| `change_score` | `FLOAT` | Yes |  |
| `threshold` | `JSON` | Yes |  |
| `pixel_count` | `INTEGER` | Yes |  |
| `area_m2` | `FLOAT` | Yes |  |
| `evidence_quality` | `JSON` | Yes |  |
| `quality_flags` | `JSON` | Yes |  |
| `mask_reference` | `VARCHAR(512)` | Yes |  |
| `model_version` | `VARCHAR(120)` | No |  |

- Check `change_type IS NULL OR change_type IN ('construction', 'demolition', 'land_disturbance', 'other')`
- Check `confidence IS NULL OR (confidence >= 0 AND confidence <= 1)`
- Check `quality_level IN ('good', 'fair', 'poor', 'unknown')`
- Index `ix_detections_after_image_id` on `after_image_id`
- Index `ix_detections_before_image_id` on `before_image_id`
- GiST index `idx_detections_geometry_gist` on `geometry`

### `cases`

| Column | PostgreSQL type | Nullable | Keys and parent deletion |
|---|---|---|---|
| `id` | `VARCHAR(36)` | No | PK |
| `detection_id` | `VARCHAR(36)` | No | UQ, FK to `detections.id` · CASCADE |
| `status` | `VARCHAR(30)` | No |  |
| `created_at` | `TIMESTAMP WITH TIME ZONE` | No |  |
| `updated_at` | `TIMESTAMP WITH TIME ZONE` | No |  |
| `recommendation` | `JSON` | No |  |
| `priority_score` | `FLOAT` | Yes |  |
| `band` | `VARCHAR(10)` | Yes |  |
| `permit_status` | `VARCHAR(30)` | No |  |
| `nearest_asset` | `JSON` | Yes |  |
| `assigned_reviewer_id` | `VARCHAR(36)` | Yes | FK to `users.id` · RESTRICT |

- Check `status IN ('new', 'needs_more_information', 'ready_for_review', 'in_review', 'awaiting_verification', 'confirmed_change', 'dismissed', 'closed')`
- Index `ix_cases_assigned_reviewer_id` on `assigned_reviewer_id`
- Index `ix_cases_status` on `status`

### `case_decisions`

| Column | PostgreSQL type | Nullable | Keys and parent deletion |
|---|---|---|---|
| `id` | `VARCHAR(36)` | No | PK |
| `case_id` | `VARCHAR(36)` | No | FK to `cases.id` · RESTRICT |
| `decided_at` | `TIMESTAMP WITH TIME ZONE` | No |  |
| `reviewer_id` | `VARCHAR(36)` | Yes | FK to `users.id` · RESTRICT |
| `decision` | `VARCHAR(30)` | No |  |
| `chosen_action` | `VARCHAR(2)` | Yes |  |
| `notes` | `TEXT` | Yes |  |
| `from_status` | `VARCHAR(30)` | No |  |
| `to_status` | `VARCHAR(30)` | No |  |
| `recommendation_snapshot` | `JSON` | No |  |

- Index `ix_case_decisions_case_id` on `case_id`

### `case_events`

| Column | PostgreSQL type | Nullable | Keys and parent deletion |
|---|---|---|---|
| `id` | `VARCHAR(36)` | No | PK |
| `case_id` | `VARCHAR(36)` | No | FK to `cases.id` · RESTRICT |
| `occurred_at` | `TIMESTAMP WITH TIME ZONE` | No |  |
| `event_type` | `VARCHAR(40)` | No |  |
| `actor_id` | `VARCHAR(36)` | Yes | FK to `users.id` · RESTRICT |
| `from_status` | `VARCHAR(30)` | No |  |
| `to_status` | `VARCHAR(30)` | No |  |
| `details` | `JSON` | No |  |

- Index `ix_case_events_case_id` on `case_id`

## Alembic history

| Order | Revision | Change |
|---|---|---|
| 1 | `b8f3c2d91a60` | Create areas, images, assets and detections |
| 2 | `ff19b93b4b3f` | Link satellite images to monitoring areas |
| 3 | `c2e8fb907a31` | Convert three JSON fields to PostGIS and add GiST indexes |
| 4 | `085ea6243c38` | Add AI metadata, allow broader geometry and null confidence |
| 5 | `d4a7c91e2f60` | Add nullable asset criticality with a range check |
| 6 | `dcc51c65136b` | Add detection quality level and change type |
| 7 | `39fd871ba391` | Constrain quality level and change type |
| 8 | `e5b1a7c3d9f2` | Add cases, decisions, footprint and forecast |
| 9 | `f2c8d4a1b7e6` | Add users, case assignment and decision attribution |
| 10 | `a7d3e9c5b1f4` | Add case events and actor attribution |
| 11 | `b9e4f1a2c6d8` | Replace is_active with account status |
| 12 | `c6a9d83f421e` | Add analyst area grants and reverse index |

## Verification scope

The PR #21 working tree passed 183 SQLite tests and the synthetic access pilot. An isolated PostgreSQL 17.12 / PostGIS 3.7.0 run upgraded from empty to head, downgraded to base and upgraded again. Alembic reported no pending operations. The run checked four EPSG:4326 columns and three expected GiST indexes. It did not test rollback of production data.

Sources include [models](../app/models/), [migration revisions](../migrations/versions/), [case routes](../app/api/cases.py) and [detection creation](../app/api/detections.py).
