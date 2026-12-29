# Original imagery and derivative lineage · issue #11

Proposed internal validation contract. See [validator](../../app/services/provenance_contract.py) and [executable examples](../../test/test_provenance_contract.py). There is no endpoint, migration or backfill in this change. Production keeps its existing checks.

## Ingestion and trust

1. The server selects an immutable object version from approved private storage. Resolve an opaque object ID through an allowlist. Never accept a client path or URL. Read the exact original bytes from the beginning, stream the SHA-256 calculation with Seif's approved helper once available, and store the lowercase digest against that version. A digest checks integrity only. Record the provider, permission to use the data and its source independently.
2. Map image_id to satellite_images.id and area_id to monitoring_area_id. Map the server-owned object_id through the existing file_reference. Retain provider, original filename, width and height in pixels, EPSG code, positive pixel sizes in CRS units, ordered bands (band_count equals their length), dtype, NoData status/value and usage restrictions. This profile covers shared numeric NoData or absent/unknown NoData. Other raster layouts require an explicit extension.
3. Use the provider's timezone-aware acquisition timestamp. Null is valid in staging only. Never infer acquisition time from a filename or upload time. The two existing NAC exports must remain staged while times are unconfirmed. Check CRS, affine transform, bounds, residual alignment and quality separately with Nada before comparison. This validator does not inspect TIFF headers or establish alignment.
4. Verify a pair against trusted canonical records and freshly computed digests before use. Preserve before/after IDs and hashes, model version, immutable configuration digest, processing timestamp and an authorized output object ID. Store the exact configuration bytes under the digest in controlled storage. The caller must ensure output ownership, configuration retention and authorization. Bind processing to the same verified byte versions.
5. On failure, stop processing. Record an event through Mohamed's shared service with actor or service identity, image ID, UTC time, correlation ID and reason code. Never emit credentials, raw paths or permit details. This proposed event awaits the shared service. Quarantine for review and never replace a trusted digest automatically.

## Acceptance

Run the contract tests in isolated cloud CI. They cover metadata round trips, zero NoData, incorrect references, missing or modified bytes, ordering, timezone and lineage checks. The in-memory reader uses synthetic bytes. Before closing #11, agree on rights and metadata, use the approved storage adapter, extend the canonical record through one coordinated migration, test persistence and audit failures on disposable PostGIS, then verify with approved imagery.
