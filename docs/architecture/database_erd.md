
# Database Design

## Project
Space-Based Infrastructure Intelligence Platform

## Initial Database Entities

The first backend implementation includes:

1. MonitoringArea
2. SatelliteImage
3. InfrastructureAsset
4. Detection

Additional entities for permits, forecasting,
verification cases, users, feedback, and audit
logging will be integrated with the responsible
team members.

## Entity Relationship Diagram

```mermaid
erDiagram
    MONITORING_AREA ||--o{ SATELLITE_IMAGE : contains
    MONITORING_AREA ||--o{ INFRASTRUCTURE_ASSET : contains
    SATELLITE_IMAGE ||--o{ DETECTION : before_image
    SATELLITE_IMAGE ||--o{ DETECTION : after_image

    MONITORING_AREA {
        int id PK
        string name
        string crs
        geometry geometry
    }

    SATELLITE_IMAGE {
        int id PK
        int monitoring_area_id FK
        string file_reference
        string provider
        datetime acquired_at
        string crs
        int width
        int height
        int band_count
    }

    INFRASTRUCTURE_ASSET {
        int id PK
        int monitoring_area_id FK
        string asset_name
        string asset_type
        geometry location
    }

    DETECTION {
        string id PK
        int before_image_id FK
        int after_image_id FK
        datetime observed_at
        geometry geometry
        string origin_category
        int component_id
        float confidence
        float change_score
        json threshold
        int pixel_count
        float area_m2
        json evidence_quality
        json quality_flags
        string mask_reference
        string model_version
    }
```

## Geographic Data Storage

The backend supports PostgreSQL with PostGIS
for native geographic geometry storage.

| Entity | Geometry column | PostgreSQL type |
|---|---|---|
| MonitoringArea | geometry | GEOMETRY (SRID 4326) |
| InfrastructureAsset | location | GEOMETRY (SRID 4326) |
| Detection | geometry | GEOMETRY (SRID 4326); Point, Polygon, or MultiPolygon values |

SQLite remains supported for local development
and automated testing, using JSON geometry storage.

The API exchanges geographic information using GeoJSON.

## Spatial Indexes

Three GiST spatial indexes have been implemented
and verified in PostgreSQL:

- monitoring_areas.geometry
- infrastructure_assets.location
- detections.geometry

These indexes support efficient geographic queries.

## Data Design Rules

- Every entity has a unique identifier.
- Satellite images reference their monitoring area.
- Infrastructure assets reference their monitoring area.
- Detections reference before and after satellite images.
- Geographic features use EPSG:4326.
- PostgreSQL uses native PostGIS geometry storage.
- SQLite uses JSON geometry storage.
- Confidence is nullable; supplied values must be between 0 and 1.
- Detection geometry accepts Point, Polygon, or MultiPolygon and is stored in the generic PostGIS GEOMETRY column.
- Optional AI metadata includes component ID, change score, threshold, pixel count, area, evidence quality, quality flags, and mask reference.
- Original satellite files are referenced, not modified.
- Restricted data must not be committed to GitHub.

## Future Database Integration

The design will later include:

- PermitRecord
- Forecast
- VerificationCase
- User
- Feedback
- AuditLog

Their schemas must be agreed with the responsible
members before implementation.

Production deployment configuration remains pending.
