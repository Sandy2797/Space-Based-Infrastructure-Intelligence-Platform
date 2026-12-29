# AI / Security / Audit Integration Coordination Requests

**Prepared by:** Backend & GIS (Sandy)  
**Purpose:** Collect the owner decisions needed to finalize the AI–backend interface and safely integrate security, provenance, and audit behavior.

These are draft messages for the relevant owners. They are not sent automatically.

---

## To Nada — AI output contract

**Subject:** AI–Backend Integration: Sample Outputs and Contract Decisions

Hi Nada,

I reviewed the current backend implementation and added a draft integration contract at:

`docs/contracts/ai-backend-detection-integration-v1-draft.md`

The backend currently accepts Point, Polygon, and MultiPolygon detection geometries. For component-level change outputs, I propose keeping Polygon/MultiPolygon as the primary geometry and retaining the actual component geometry rather than replacing it with a centroid. The current API interprets detection GeoJSON as longitude/latitude and stores it in EPSG:4326, so please confirm that your output uses this convention or provide the source CRS so we can agree how to represent it.

Please send:
1. One representative GeoJSON Feature/FeatureCollection exactly as your pipeline emits it.
2. One representative CSV row and mask metadata/sample.
3. Definitions and range for change_score and threshold.
4. Confirmation that confidence remains null until calibrated, plus its eventual calibration meaning.
5. The exact definitions for evidence-quality classes 0–3 and handling of 255/NoData.
6. The quality_flags vocabulary and model/model-run version fields.
7. Approximate and maximum output sizes, expected formats, and which artifacts need long-term retention.
8. NAC_2022.tif and NAC_2026.tif acquisition timestamps, source/product details, CRS, and monitoring-area association.

The image endpoint registers metadata and a file reference; it does not upload raster bytes. The detection endpoint accepts JSON and a mask reference; it does not upload masks or CSV/GeoJSON artifacts. I will finalize upload/storage behavior only after we agree on formats, size limits, storage, and access control.

I have marked the contract as a draft so that we do not mistake proposed semantics for approved ones. Once you send the examples and definitions, I will update the schema and publish the agreed version.

Thanks,
Sandy

---

## To Seif — shared security/provenance integration

**Subject:** Backend Contract Coordination: Shared User, Image Integrity, and Provenance

Hi Seif,

I am documenting the AI/backend interface and want to align it with your security implementation before we add overlapping models or services.

The current backend uses one shared SQLAlchemy `Base`, `SessionLocal`, and `get_db()` in `app/db/database.py`. The current satellite-image model stores metadata and a file reference; it does not yet have a SHA-256 field or a complete persistent provenance/artifact model.

Please confirm the integration proposal:
1. Sandy owns the shared User ORM model and migration on the backend Base.
2. Your authentication implementation integrates with that model and does not introduce a second Base/session/User table.
3. Image SHA-256 is computed from the exact original file bytes; derived artifact hashes remain separate.
4. Provenance/artifact references use approved storage keys rather than unrestricted local paths.
5. Your security layer calls the shared audit service/model rather than creating a competing persistent audit store.

Please send the required User fields/role assumptions, auth dependency interface, refresh-session requirements, and provenance metadata fields. I will align the backend migration and service contracts with those decisions.

Thanks,
Sandy

---

## To Mohamed — audit event contract

**Subject:** Audit Integration: Event Vocabulary and Persistence Contract

Hi Mohamed,

I am preparing the backend integration for AI detections, image registration, evidence artifacts, and security events. Before I add persistent audit storage, I want to use your agreed event vocabulary rather than create a parallel audit design.

Please provide the proposed:
1. Event names/types for image registration, detection creation/update, artifact creation/access/integrity failure, verification decisions, feedback, authentication, and authorization failures.
2. Required event fields (actor, action, resource type/ID, timestamp, outcome, correlation/request ID, and relevant metadata).
3. Redaction rules for credentials, tokens, personal data, restricted imagery, and permit information.
4. Retention and access policy.
5. Whether audit events need immutable append-only behavior and how evaluation consumes them.

I will own the persistent backend model/service integration, while your evaluation and feedback workflow can consume the agreed events. Seif's security events should feed the same interface.

Thanks,
Sandy

---

## Backend verification still requiring the running environment

The repository confirms that image registration is implemented, but it cannot establish whether the two named NAC files are registered in the active database. Run the following against the same environment used by the API after confirming the database URL and credentials:

```sql
SELECT id, monitoring_area_id, provider, file_reference, acquired_at, crs,
       width, height, band_count
FROM satellite_images
WHERE file_reference ILIKE '%NAC_2022.tif%'
   OR file_reference ILIKE '%NAC_2026.tif%'
ORDER BY acquired_at;
```

If the file references are stored as object keys or absolute paths rather than basenames, search by the corresponding suffix or storage key. Do not register duplicates until this query and the storage inventory have been checked.
