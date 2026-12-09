# GIS Ingestion and Processing Design

## 1. Purpose
This document describes the current Backend and GIS ingestion responsibilities and the boundary between implemented processing and future integrations.

## 2. Satellite Image Registration
The current image registration API is:

`POST /api/v1/images`

It stores:
- Monitoring area identifier.
- Provider.
- File reference.
- Acquisition timestamp.
- Source CRS metadata.
- Raster width.
- Raster height.
- Band count.

The acquisition timestamp must be timezone-aware and is normalized to UTC.

Raster metadata extraction is a separate preparation step, not part of the API endpoint. `prepare_image_registration(file_path, monitoring_area_id, provider, acquired_at)` opens a locally accessible raster with Rasterio, extracts metadata, and prepares a `SatelliteImageCreate` payload. `POST /api/v1/images` accepts that metadata payload and persists it with a file-reference string; it does not open, upload, or verify the referenced raster. The production storage provider and file-reference convention remain undecided.

## 3. Monitoring Areas
The monitoring area API accepts Polygon or MultiPolygon GeoJSON.

Input geometry is validated and transformed into EPSG:4326 before storage.

Endpoints:
- `POST /api/v1/monitoring-areas`
- `GET /api/v1/monitoring-areas`
- `GET /api/v1/monitoring-areas/{area_id}`

## 4. Infrastructure Assets
The infrastructure asset API supports:
- Point.
- MultiPoint.
- LineString.
- MultiLineString.
- Polygon.
- MultiPolygon.

Incoming geometries are validated and transformed into EPSG:4326. The complete asset geometry must be covered by its associated monitoring area.

Endpoints:
- `POST /api/v1/infrastructure-assets`
- `GET /api/v1/infrastructure-assets`
- `GET /api/v1/infrastructure-assets/{asset_id}`

The collection endpoint supports monitoring area, asset type, and bounding-box filters.

## 5. Detection Geometry
The detection API accepts GeoJSON Point, Polygon, and MultiPolygon geometry. Coordinates use longitude and latitude order.

Detection records reference before and after satellite images. The backend validates that:
- Both images exist.
- The image identifiers differ.
- Both images belong to the same monitoring area.
- The before image was acquired earlier.
- Both image CRS metadata values match.
- The observation timestamp is timezone-aware.
- Confidence is between 0 and 1.

The backend schema and API currently accept Point, Polygon, and MultiPolygon geometries. This describes the implemented backend schema, not final approval of AI output semantics; the AI component owner must still confirm the agreed payload, geometry meaning, CRS, and mask-reference convention.

## 6. Spatial Storage
PostgreSQL uses PostGIS geometry columns with SRID 4326.

Current geometry columns:
- `monitoring_areas.geometry`: GEOMETRY.
- `infrastructure_assets.location`: GEOMETRY.
- `detections.geometry`: generic GEOMETRY (SRID 4326), accepting Point, Polygon, and MultiPolygon values.

SQLite uses JSON geometry storage for local development and automated tests.

GiST spatial indexes are implemented for the three PostgreSQL geometry columns.

## 7. Spatial Queries
The backend provides a nearby-detection endpoint:

`GET /api/v1/detections/near-asset/{asset_id}?radius_m=500`

PostgreSQL uses PostGIS `ST_DWithin` with geography-based distance calculations. SQLite uses a local metric projection for test calculations.

The endpoint restricts results to the infrastructure asset's monitoring area.

## 8. File Integrity and Storage
Original satellite imagery must remain unchanged.

The database stores metadata and file references rather than raster bytes in ordinary database rows. The final production file/object storage provider and access mechanism remain to be confirmed.

## 9. Current Processing Boundaries
**Implemented:**
- Image metadata registration.
- Raster metadata extraction.
- Geometry validation.
- CRS transformation.
- Monitoring area and infrastructure asset persistence.
- Detection persistence and retrieval.
- PostGIS spatial queries.

**Pending:**
- Production raster/object storage provider, upload workflow, file-reference convention, and access mechanism.
- AI inference and evidence-quality integration.
- Final AI payload semantics and evidence-quality contract (the backend geometry types are already implemented as Point, Polygon, and MultiPolygon).
- Forecast integration.
- Permit data integration.
- NBVE integration.

## 10. Integration Requirements
Before changing the detection schema, agree on:
- Geometry type and CRS.
- Detection JSON structure.
- Model version.
- Confidence and uncertainty semantics.
- Evidence-quality fields.
- Mask or raster reference requirements.
- Forecast fields and timestamps.

See `docs/API.md` for current API contracts.
