# System Data Flow

## 1. Overview
This document describes how approved satellite imagery and GIS information move through the platform and how the team components are expected to integrate.

## 2. End-to-End Data Flow

```mermaid
flowchart TD
    A["Approved Satellite Imagery and GIS Data"]
    B["Sandy: Image Registration and GIS Processing"]
    C["Image Metadata and Spatial Database"]
    D["Nada: AI Change Detection and Evidence Quality"]
    E["Sandy: Detection Validation and Persistence"]
    F["Infrastructure Asset and Authorized Permit Context"]
    G["Rana: Next-Best-Verification Engine"]
    H["Verification Case Storage"]
    I["GIS Dashboard"]
    J["Mohamed: Reviewer Feedback"]
    K["Feedback and Audit Records"]
    L["Seif: Security and Access Control"]

    A --> B
    B --> C
    C --> D
    D --> E
    E --> F
    F --> G
    G --> H
    H --> I
    I --> J
    J --> K

    L -.-> B
    L -.-> E
    L -.-> H
    L -.-> I
    L -.-> K
```

The diagram represents the intended end-to-end workflow. Not every connection is implemented yet.

## 3. Component Inputs and Outputs

| Component | Owner | Input | Output |
|---|---|---|---|
| Image registration | Sandy | Approved imagery metadata and file references | Registered image records |
| GIS processing | Sandy | Monitoring boundaries and asset geometries | Validated geometries in EPSG:4326 |
| AI processing | Nada | Before/after image references | Detected changes, classification, confidence and evidence quality |
| Detection persistence | Sandy | Detection results | Validated and stored detection records |
| Asset and permit context | Sandy | Detection and asset information; authorized permit data when integrated | Context for verification |
| NBVE | Rana | Detection and contextual information | Ranked verification recommendations |
| Dashboard | Rana | Detections and verification cases | Monitoring interface |
| Feedback and audit | Mohamed | Reviewer actions and feedback | Feedback and audit records |
| Security | Seif | User identity and access requests | Authentication and access controls |

## 4. Current Backend Storage

Implemented database entities:
- MonitoringArea.
- SatelliteImage.
- InfrastructureAsset.
- Detection.
- Verification case, decision and history event.
- User and, in PR #21, analyst monitoring-area grant.

See the [schema reference](../database-architecture.md) for physical table names and relationships.

The backend supports PostgreSQL with PostGIS for native geometry storage and spatial queries. This configuration has been tested locally using Docker. SQLite is supported for development and automated tests.

Monitoring areas and assets use EPSG:4326 storage. Detections must already use EPSG:4326 and can be points, polygons or multipolygons. A map marker cannot replace the original geometry.

Satellite image metadata and file references are stored in the database. Registration does not itself upload or process the referenced raster file.

Original satellite imagery must remain unchanged. Production file/object storage remains to be selected.

## 5. Implemented API Communication

The backend currently provides:
- Monitoring area creation and retrieval.
- Infrastructure asset registration, retrieval, and filtering.
- Satellite image metadata registration and retrieval.
- Detection creation, retrieval, and filtering.
- Nearby detection queries around infrastructure assets.

API request and response details are documented in `docs/API.md`.

### Detection to decision

1. Register two image metadata records in one monitoring area. Validate source dates and CRS before accepting a detection.
2. Store the detection and create its case in one transaction. Record the NBVE result even if missing confidence prevents ranking.
3. Resolve the signed-in user from the database. Filter cases before counting or paging. PR #21 scopes analysts to granted areas. Reviewers see their assigned cases.
4. An admin can reassign the case. An authorized reviewer can submit an eligible decision. Save authenticated attribution and preserve the recommendation snapshot.
5. Retrieve case history separately from security audit events. The audit writer still needs a persistent store.

The [synthetic pilot](../KNOWN_ISSUES.md#verification-by-revision) exercised the backend. A live dashboard run, real AI input, permit lookup and feedback integration remain open.

## 6. Integration Dependencies

- Nada supplies an authorized AI sample and evidence provenance.
- Rana verifies recommendation route ownership, ranking behavior and dashboard field mapping.
- Seif supplies resource authorization helpers. Sandy integrates them into the backend routes.
- Mohamed supplies durable audit storage and the feedback contract. Seif connects the event emitter.

Independent development may use clearly labelled mock data until these contracts are agreed.

## 7. Important Constraints

- Only approved satellite imagery and authorized permit information may be used.
- Missing permit records must not automatically indicate illegal activity.
- AI confidence, classification, and uncertainty must be preserved.
- Verification recommendations must remain subject to human review.
- Restricted information must be controlled and auditable.

## 8. Implementation Status

**Implemented and locally tested:**
- FastAPI backend and versioned API.
- Satellite image metadata registration and raster metadata extraction.
- Monitoring area creation and retrieval.
- Infrastructure asset registration, retrieval, filtering, and geometry validation.
- Detection creation, persistence, retrieval, and filtering.
- CRS transformation and EPSG:4326 geometry storage.
- PostgreSQL/PostGIS integration and spatial indexes.
- Nearby detection spatial query.
- Automated tests and GitHub Actions workflow.

**Pending or dependent on integration:**
- Production database deployment.
- Production raster file/object storage.
- Real AI results and provisional scoring policy.
- Permit lookup and source permissions.
- Authorization for related resources.
- Live dashboard verification.
- Feedback and durable audit integration.

This document distinguishes the implemented Backend and GIS functionality from the remaining platform-wide integrations.
