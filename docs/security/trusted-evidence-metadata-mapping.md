# Trusted Evidence Metadata Mapping — Nada / Seif

**Status:** Integration-preparation note; not a database schema or a frozen API contract.
**Owners:** Nada (AI/evidence semantics), Seif (integrity/provenance controls), Sandy (shared model, storage and migration integration).
**Basis:** Nada's proposed AI/evidence payload and metadata handover, Rana's Case API contract v0.2, and the current standalone security provenance helpers.

This document records a safe field mapping for integration planning. It does not authorize sharing restricted source imagery, define a storage path, or replace Sandy's shared image model.

## 1. Original GeoTIFF evidence

Nada's current AI input is GeoTIFF (.tif). The described sources are Sentinel-2 Surface Reflectance Harmonized and Google Dynamic World. The current imagery uses EPSG:32636 at 10 m resolution; AOI and exported detection geometries use EPSG:4326 where applicable.

For each original image, preserve the following source facts:

| Source fact | Security/provenance handling | Integration status |
|---|---|---|
| Registered image ID | Link to the existing backend image record; current backend image IDs are integers | Backend record exists; do not create a second image table |
| Original filename | Preserve as metadata after safe filename validation | Supported by the standalone provenance model |
| Provider / dataset | Preserve provider and dataset identity | Nada provided current source names |
| Acquisition date/time | Preserve as timezone-aware UTC | Metadata contract to map to Sandy's image schema |
| Original CRS | Preserve source CRS (currently EPSG:32636) | Must not be replaced by the API geometry CRS |
| Spatial resolution | Preserve units and value (currently 10 m) | Metadata mapping |
| Dimensions | Preserve raster width and height | Metadata mapping |
| Bands | Preserve band count and available band descriptions/information | Metadata mapping |
| NoData | Preserve NoData metadata; do not invent a value when absent | Metadata mapping |
| Original file SHA-256 | Hash the exact original file bytes at the approved ingestion boundary | Standalone streaming hash helper exists; DB persistence pending |
| Licensing / usage restrictions | Preserve applicable source terms and access classification | Provider permissions must be confirmed before restricted data is shared |

The current standalone EvidenceProvenance model already represents source provider, dataset identifier, acquisition time, receipt time, file identifier, safe original filename, SHA-256 digest, access classification, integrity status, and derivative parent/history. It is a validation model, not a persisted database record.

## 2. Detection payload mapping

Nada's illustrative detection output should map to the existing backend Detection contract without discarding evidence fields.

| Nada field | Intended meaning | Mapping / rule |
|---|---|---|
| component_id | AI connected-component identifier | Preserve as source component metadata; it is not the backend detection UUID |
| before_image_id / after_image_id | Registered source images | Reference existing image IDs |
| observed_at | Observation timestamp | Store as UTC |
| geometry | Existing GeoJSON Point | Keep the current Point field for compatibility and map markers |
| Polygon component geometry | Actual detected area | Store in the separate optional footprint Polygon field; do not replace geometry |
| origin_category | human_made / natural / uncertain | Use uncertain until classification is implemented and validated |
| confidence | Calibrated probability, if one exists | Keep null for the current baseline; do not convert change_score into confidence |
| change_score | Mean spectral difference for the component | Preserve as its own metric |
| threshold | Detection threshold used | Preserve as its own field |
| threshold_method | Method used to select threshold (example: P95) | Preserve in the versioned detection contract; confirm if not yet represented in the shared schema |
| pixel_count | Number of changed pixels | Preserve as integer metadata |
| area_m2 | Estimated component area | Preserve with square-metre units |
| model_version | AI / processing version | Preserve exactly |
| evidence_quality | Dynamic World evidence-quality distribution | Preserve the original object and its semantics |
| quality_flags | Known limitations / review flags | Preserve without silently removing uncertainty flags |
| mask_reference | Reference to the generated change mask | Must resolve through an approved backend-controlled storage identifier; do not accept arbitrary client filesystem paths |

The existing Point geometry remains the map marker. The Polygon footprint represents the actual connected-component area. Any Point derived from a Polygon must use a documented method such as its centroid and must not replace the footprint.

## 3. Keep confidence, change score and quality concepts separate

The current image-differencing baseline does not produce a calibrated probability. Therefore:

- confidence remains null until calibrated and validated.
- change_score remains the mean spectral difference; it is not confidence.
- origin_category remains uncertain until a validated classification stage is available.
- threshold and threshold_method describe the detection procedure, not confidence.

Nada's exploratory evidence-quality raster uses:
- 0: no transition.
- 1: lower probability.
- 2: moderate evidence.
- 3: higher evidence.
- 255: invalid / NoData.

The percentages in Nada's sample object (quality_0_pct through quality_255_pct) describe that Dynamic World transition evidence. They must not be collapsed into Rana's separate good/fair/poor/unknown image-quality level. Image-quality fields such as cloud cover, spatial resolution and alignment quality are a different concept and require a separately agreed mapping before they are used by NBVE.

The supplied quality flags should remain visible, including ground-truth-not-available, origin-not-classified, confidence-not-calibrated and alignment-not-fully-validated.

## 4. Hashes and derivative lineage

- Calculate SHA-256 over the original GeoTIFF bytes before transformations.
- Verify future reads/processing against the stored trusted digest.
- Preserve original source files unchanged.
- Treat generated masks, previews and other derivatives as separate artifacts with their own references and, where they are retained as evidence, their own hashes.
- Connect each derivative to the original evidence/image ID and record processing version, processing time and configuration.
- A hash verifies byte-level integrity relative to a trusted digest; it does not prove provider identity or legal authenticity.
- A mismatch, missing original or failed verification must not be represented as verified evidence.

The mask_reference value in an AI response is not itself a trusted storage authorization. Sandy must confirm the canonical storage key/object-reference format and approved storage boundary before persistence or retrieval is implemented.

## 5. Coordinate and data-handling rules

- Preserve the source raster's original CRS and raster metadata.
- Keep API GeoJSON coordinates in EPSG:4326 and longitude/latitude order as specified by the case contract.
- Do not rewrite the original raster merely to change its CRS.
- Use only imagery and derived products permitted by the relevant provider terms.
- Confirm storage, processing and redistribution permissions before exchanging any restricted imagery.
- Keep raw imagery, private datasets, credentials and permit records out of Git.

## 6. Current evidence maturity

Nada reports 14,438 candidate change components, a GeoJSON of component geometries, an enriched CSV, a P95 binary change mask, an exploratory evidence-quality raster/visualization and a 40-component human-review sample.

These outputs are available for integration testing, but final human verification, calibrated confidence and validated classification remain pending. They must not be presented as ground-truth-confirmed construction labels or legal findings.

## 7. Integration boundaries and remaining handovers

### Seif can prepare independently
- Validate the SHA-256 digest and provenance metadata structure.
- Preserve derivative parent/processing relationships.
- Add tests for missing, modified and mismatched evidence.
- Document secure handling of storage references and source metadata.
- Keep the evidence contract separate from the database schema.

### Requires Sandy
- Canonical shared image/evidence model fields.
- Approved storage root/object-key format and access controls.
- Migration ownership and persistence design.
- Image registration/preview integration points.
- Whether additional Detection columns such as threshold_method and mask reference are added to the shared schema.

### Requires Nada
- Confirmation of final output field names and types.
- Confirmation of the exact band/NoData representation and evidence-quality distribution.
- Confirmation of model/processing configuration fields.
- Provider-specific permitted-use and redistribution details where the team needs to exchange restricted artifacts.

No shared database model or migration should be changed from this preparation note alone.
