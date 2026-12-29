# Phase 24A–C · Area 9 multispectral handoff

[Example manifest](phase24.example.json) · [Read-only validator](../../scripts/validate_phase24.py) · [Synthetic fixtures](../../test/test_phase24.py)

## 24A · Files to exchange privately

Keep the registered RGB pair and Phase 19A schema unchanged. Supply two separate multiband TIFFs that actually produced the baseline. Do not reference the original RGB hashes for a four-band run. Preserve original exports and send any alignment or stacking recipe, source IDs and original hashes with the processing configuration. Keep the exact processing configuration file, scripts and repair log. Mark reconstructed scripts as reconstructed.

Copy the example into a private run.json. Replace every example value including placeholder hashes, timestamp, threshold and restrictions. Include the precise score definition and threshold method in the configuration. Use the numeric threshold actually applied. The validator checks the configuration digest only. Do not put secrets, signed URLs or local paths in metadata. Hash the final bytes of both TIFFs, configuration, CSV and GeoJSON using lowercase SHA-256. Transfer the trusted manifest separately from the files when possible.

For each source, use a distinct opaque object_id, its original basename and one observation description.

| kind | Fields |
| --- | --- |
| single | One scene ID and a confirmed acquired_at with timezone |
| composite | start_inclusive, end_exclusive, reducer and contributing scene_ids. Leave acquired_at null. |
| unconfirmed | No timestamp or reducer. Keep unknown scene_ids empty. Never infer time from a filename. |

Use ISO 8601 with timezone for processed_at and all observation times. Unconfirmed sources or missing scene IDs are named in pending_source_metadata. Keep these on hold. Confirm licensing, source authenticity, alignment residuals and processing lineage independently before any registration.

## 24B · Physical checks

The first profile expects self-contained GeoTIFFs on the Phase 19A reference grid. EPSG:32636, 2925 × 2804, 10 m, upper left 360000 E and 3336300 N. Supply the first six affine coefficients in Rasterio order. Each TIFF must have exactly B2, B3, B4 and B8 once, with descriptions in the actual stored order. Order must agree across the pair. Declare the common per-file dtype and numeric NoData value or null if absent. Zero is distinct from absent.

If descriptions are missing, bands are separate, or a grid differs, keep the originals unchanged and flag the mismatch for a reviewed adapter. Do not edit a header or resample solely to pass. This is a metadata and file consistency check. It cannot confirm band semantics, correct cloud masking or image quality.

## 24C · Candidate exchange

Retain the raw CSV and repaired GeoJSON. If their names or columns differ, prepare separate exchange copies with a documented mapping. Use UTF-8 CSV, one unique nonnegative integer component_id per record. The exact header and one invented example follow.

```csv
component_id,pixel_count,area_m2,change_score,confidence,origin_category,change_type,quality_flags
0,2,200,0.35,,uncertain,,"[""example""]"
```

Use a GeoJSON FeatureCollection with one Polygon or MultiPolygon per ID. Each feature's properties must contain the same eight fields with native JSON types. Feature order is irrelevant. If present, the top-level feature id must agree with component_id. Supply closed, valid rings in EPSG:4326 longitude then latitude, within the Area 9 study rectangle. Omit any crs member. Do not silently repair, reproject, renumber or drop rows.

```json
{"type":"Feature","properties":{"component_id":0,"pixel_count":2,"area_m2":200,"change_score":0.35,"confidence":null,"origin_category":"uncertain","change_type":null,"quality_flags":["example"]},"geometry":{"type":"Polygon","coordinates":[[[31.6,30],[31.601,30],[31.6,30.001],[31.6,30]]]}}
```

- area_m2 is flagged raster area, 100 times pixel_count within 0.01 square metres. It is independent of repaired vector area.
- change_score is finite and uses the declared scale. Keep confidence null in JSON and blank or null in CSV until calibration.
- origin_category accepts uncertain, human_made or natural. Leave change_type null when unknown. Otherwise use construction, demolition, land_disturbance or other. A spectral difference alone cannot establish origin or permit status.
- quality_flags is a JSON array of strings, also in the CSV cell. Use [] when empty. Use identical order in both exports.

## Private validation

In an authorized isolated runner with the project dependencies, mount immutable files read-only. Do not commit real data or attach private files to public CI logs. Run from the repository root.

```sh
python -m scripts.validate_phase24 run.json early.tif late.tif config.json candidates.csv repaired.geojson --expected 14243
```

The optional count pins this specific batch. The command stops on the first error and returns a nonzero exit. CSV record and feature numbers start at one and may differ across files. Resolve discrepancies against the originals and rerun. Preserve the prior versions and hashes.

A successful result reports the count and outstanding metadata. It does not import, approve, train, or verify the accuracy of detections. Confirm preservation against the pre-repair inventory separately. Keep this candidate exchange apart from the independent human annotation CSVs.
