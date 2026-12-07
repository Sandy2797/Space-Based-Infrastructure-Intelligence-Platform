# Trusted Evidence and File Integrity Design — Proposal

## Purpose
Provide traceability for approved satellite imagery and derivatives, and detect changes after registration. This is a design proposal; storage/database fields must be aligned with the backend owner before implementation.

## Proposed provenance record
| Field | Type / example | Purpose |
|---|---|---|
| evidence_id | UUID | Stable platform identifier |
| source_provider | Text / provider name | Identifies the data source |
| source_dataset_id | Text / provider reference | Links to an upstream dataset/scene where available |
| acquisition_datetime | UTC datetime or null | When imagery was acquired, if supplied |
| received_at | UTC datetime | When the platform received the file |
| original_filename | Sanitized text or null | User-supplied name for reference only; never use as storage path |
| storage_object_key | Opaque storage key | Internal file reference, not a public filesystem path |
| media_type | Validated MIME/type | Records the detected file type |
| file_size_bytes | Integer | Supports upload validation and auditing |
| hash_algorithm | `sha256` | Identifies digest algorithm |
| content_digest | 64-character hex digest | Detects content changes |
| access_classification | Approved enum | Drives data-access policy |
| integrity_status | `pending`, `verified`, `mismatch`, `missing`, `error` | Prevents unverified items being silently treated as trusted |
| parent_evidence_id | UUID or null | Links derivative to original/parent |
| processing_version | Text or null | Records processing code/version |
| processing_history | Structured events/reference | Describes transformations and timestamps |
| registered_by | User/service identity | Accountability for registration |

## Integrity workflow
1. Accept only data from an approved source and an authorized user.
2. Validate upload size and actual content/type; do not trust filename or client-supplied MIME type.
3. Generate an opaque storage key; keep the original filename as metadata only.
4. Stream the file through SHA-256 calculation rather than loading a large raster entirely into memory.
5. Store the original separately and prevent ordinary processing code from overwriting it. Strong immutability requires storage-level controls such as versioning or object lock where supported; application convention alone is not immutable storage.
6. Persist provenance metadata and the initial digest with the database record.
7. When verifying, stream the stored object again, recompute SHA-256, and compare using a constant-time digest comparison where applicable.
8. On mismatch, missing object, or verification error, set a non-verified status, record an audit event, and prevent the item from being represented as verified evidence without a clear warning.
9. Save processed outputs as new objects. Link each derivative to its parent and record processing version/history; never overwrite the original.

## Security limitations
- A SHA-256 digest detects content changes relative to a trusted stored digest. It does not prove who supplied the file or that the source itself is authentic.
- If an attacker can change both the file and the stored digest/database record, a plain hash alone may not detect the coordinated change. Restrict metadata write access and consider signed manifests or separately protected audit storage if the threat model requires it.
- The application should not claim forensic chain-of-custody or legal authenticity unless the team designs and validates the required controls and operating procedures.

## Decisions required
- Confirm the storage technology and whether versioning/object lock is available.
- Confirm which raster formats and maximum file sizes are in scope.
- Confirm who can register, verify, replace, or deprecate evidence.
- Confirm retention requirements and where audit events are stored.
- Confirm canonical field names with the backend and AI/data teams before creating shared models or API contracts.


## Current standalone implementation status

The current standalone Pydantic model is in `security/integrity/provenance.py`. It validates:
- `source_provider`, optional `source_dataset_id`, optional UTC `acquisition_datetime`, and UTC `received_at`.
- `file_identifier`, optional safe `original_filename`, and `registered_by`.
- SHA-256 algorithm and a 64-character hexadecimal digest.
- A string `access_classification`, integrity status, optional parent evidence ID, processing version, and immutable processing-history tuple.
- Self-parent rejection and derivative requirements for processing version/history.

The model is an in-memory validation component. It does not create or persist a shared database record.

The current model does not yet include all proposed fields above, including a canonical `storage_object_key`, `media_type`, `file_size_bytes`, or a persisted hash-calculation timestamp. Its access classification is currently a validated string, not the final shared enum. These differences must be resolved with Sandy and Nada before changing shared schemas or writing migrations.

The upload validator checks the filename, extension, leading signature, size and SHA-256. A matching signature is only an early filter; it is not proof that the entire raster is valid. The shared image-ingestion workflow must parse the full file with its approved Rasterio/GDAL pipeline and apply an approved storage-root restriction.

No original-image immutability, storage access control, database persistence, or production verification workflow is claimed by this standalone model.
