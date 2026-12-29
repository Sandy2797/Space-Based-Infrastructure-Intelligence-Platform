"""Read-only Phase 24 handoff check. Run with python -m scripts.validate_phase24."""
import argparse
import csv
import hashlib
import json
import math
import re
from pathlib import Path
from typing import Annotated, Literal

import rasterio
from pydantic import AwareDatetime, Field, ValidationError, model_validator
from shapely.errors import GEOSException
from shapely.geometry import box, shape

from app.services.provenance_contract import Contract, Count, Digest, Key, Text

AOI = box(31.55, 29.90, 31.85, 30.15)
GRID = (10., 0., 360000., 0., -10., 3336300.)
SIZE = (2925, 2804)
UInt = Annotated[int, Field(ge=0)]


def require(ok, message):
    if not ok:
        raise ValueError(message)


class Scene(Contract):
    object_id: Key
    sha256: Digest
    provider: Text
    original_filename: Annotated[str, Field(pattern=r"^[^/\\:]+\.[tT][iI][fF][fF]?$")]
    usage_restrictions: Text
    bands: tuple[Text, ...]
    dtype: Text
    nodata: float | None
    crs: Literal["EPSG:32636"]
    width: Count
    height: Count
    transform: tuple[float, float, float, float, float, float]
    kind: Literal["single", "composite", "unconfirmed"]
    scene_ids: tuple[Text, ...]
    acquired_at: AwareDatetime | None = None
    start_inclusive: AwareDatetime | None = None
    end_exclusive: AwareDatetime | None = None
    reducer: Text | None = None
    processing: Text

    @model_validator(mode="after")
    def metadata(self):
        require((self.width, self.height) == SIZE and self.transform == GRID,
                "Expected the Area 9 grid")
        require(len(self.bands) == 4 and set(self.bands) == {"B2", "B3", "B4", "B8"},
                "Expected each of B2 B3 B4 B8 exactly once")
        if self.kind == "composite":
            require(self.acquired_at is None and self.reducer and self.start_inclusive
                    and self.end_exclusive and self.start_inclusive < self.end_exclusive,
                    "Composite requires a valid interval and reducer")
        else:
            require(self.reducer is None and self.start_inclusive is None
                    and self.end_exclusive is None, "Unexpected composite metadata")
            require((self.acquired_at is not None) == (self.kind == "single"),
                    "Supply only confirmed acquisition times")
        if self.kind == "single":
            require(len(self.scene_ids) == 1, "Expected one scene ID")
        require(len(set(self.scene_ids)) == len(self.scene_ids), "Repeated scene ID")
        return self


class Run(Contract):
    schema_version: Literal["24A"]
    area_id: Literal[9]
    before: Scene
    after: Scene
    model_version: Text
    processed_at: AwareDatetime
    configuration_sha256: Digest
    threshold: float
    score_units: Text
    candidate_count: UInt
    csv_sha256: Digest
    geojson_sha256: Digest

    @model_validator(mode="after")
    def chronology(self):
        a, b = self.before, self.after
        require(a.object_id != b.object_id and a.sha256 != b.sha256, "Repeated source")
        require(a.bands == b.bands, "Band order differs between inputs")
        for scene in (a, b):
            end = scene.acquired_at or scene.end_exclusive
            require(end is None or end <= self.processed_at, "Processing precedes imagery")
        end = a.acquired_at or a.end_exclusive
        start = b.acquired_at or b.start_inclusive
        if end and start:
            require(end <= start if a.end_exclusive else end < start, "Reversed or overlapping inputs")
        return self


def check_bytes(path, digest, role):
    with path.open("rb") as stream:
        require(hashlib.file_digest(stream, "sha256").hexdigest() == digest,
                f"{role} digest mismatch")


def check_scene(path, scene):
    require(path.name == scene.original_filename, "Unexpected TIFF filename")
    check_bytes(path, scene.sha256, scene.object_id)
    with rasterio.Env(GDAL_PAM_ENABLED="NO", GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        with rasterio.open(path, driver="GTiff") as src:
            require(src.driver == "GTiff" and src.crs and src.crs.to_epsg() == 32636
                    and (src.width, src.height) == SIZE and tuple(src.transform)[:6] == GRID,
                    "TIFF grid mismatch")
            require(src.count == 4 and src.descriptions == scene.bands
                    and src.dtypes == (scene.dtype,) * 4
                    and src.nodatavals == (scene.nodata,) * 4, "TIFF band or NoData mismatch")


class Candidate(Contract):
    component_id: UInt
    pixel_count: Count
    area_m2: float
    change_score: float
    confidence: None
    origin_category: Literal["human_made", "natural", "uncertain"]
    change_type: Literal["construction", "demolition", "land_disturbance", "other"] | None
    quality_flags: tuple[Text, ...]

    @model_validator(mode="after")
    def area(self):
        require(self.pixel_count <= SIZE[0] * SIZE[1]
                and abs(self.area_m2 - 100 * self.pixel_count) < .01, "Flagged area mismatch")
        return self


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "Duplicate JSON key")
    return result


def parse(raw):
    return json.loads(raw, object_pairs_hook=unique, parse_constant=invalid_constant)


def invalid_constant(_):
    raise ValueError("Nonfinite JSON constant")


def csv_candidate(row):
    require(None not in row and None not in row.values(), "Malformed CSV row")
    for name in ("component_id", "pixel_count"):
        require(re.fullmatch(r"0|[1-9][0-9]*", row[name]), "Expected unsigned integer")
        row[name] = int(row[name])
    for name in ("area_m2", "change_score", "quality_flags"):
        row[name] = parse(row[name])
    for name in ("confidence", "change_type"):
        if row[name] in ("", "null"):
            row[name] = None
    return Candidate.model_validate_json(json.dumps(row, allow_nan=False))


def check_geometry(g):
    require(isinstance(g, dict) and g.get("type") in ("Polygon", "MultiPolygon")
            and "crs" not in g, "Expected a footprint in longitude/latitude")
    parts = [g["coordinates"]] if g["type"] == "Polygon" else g["coordinates"]
    require(isinstance(parts, list) and parts, "Missing polygons")
    for part in parts:
        require(isinstance(part, list) and part, "Missing rings")
        for ring in part:
            require(isinstance(ring, list) and len(ring) >= 4 and ring[0] == ring[-1],
                    "Unclosed or short ring")
            for point in ring:
                require(isinstance(point, list) and len(point) == 2
                        and all(type(v) in (float, int) and math.isfinite(v) for v in point),
                        "Invalid coordinate")
    polygon = shape(g)
    require(not polygon.is_empty and polygon.is_valid and AOI.covers(polygon),
            "Invalid geometry or outside Area 9")


def check_candidates(table, features, count):
    records = {}
    with table.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream, strict=True)
        require(sorted(reader.fieldnames or []) == sorted(Candidate.model_fields),
                "CSV header mismatch")
        for i, row in enumerate(reader, 1):
            try:
                item = csv_candidate(row)
                require(item.component_id not in records, "Duplicate CSV ID")
                records[item.component_id] = item
            except (ValueError, TypeError, KeyError) as exc:
                raise ValueError(f"Invalid CSV record {i}") from exc
    doc = parse(features.read_bytes())
    require(isinstance(doc, dict) and doc.get("type") == "FeatureCollection"
            and "crs" not in doc and isinstance(doc.get("features"), list), "Invalid GeoJSON")
    require(len(doc["features"]) == len(records) == count, "Count mismatch")
    for i, feature in enumerate(doc["features"], 1):
        try:
            require(isinstance(feature, dict) and feature.get("type") == "Feature"
                    and "crs" not in feature, "Invalid feature")
            item = Candidate.model_validate_json(json.dumps(feature["properties"], allow_nan=False))
            if "id" in feature:
                require(type(feature["id"]) in (str, int)
                        and str(feature["id"]) == str(item.component_id), "Feature ID mismatch")
            require(records.pop(item.component_id, None) == item, "Duplicate, missing or different record")
            check_geometry(feature["geometry"])
        except (ValueError, TypeError, KeyError) as exc:
            raise ValueError(f"Invalid or unmatched GeoJSON feature {i}") from exc
    require(not records, "Unmatched rows")
    return count


def validate(manifest, before, after, config, table, features, expected=None):
    raw = manifest.read_bytes()
    parse(raw)
    run = Run.model_validate_json(raw)
    if expected is not None:
        require(run.candidate_count == expected, "Unexpected batch size")
    check_scene(before, run.before)
    check_scene(after, run.after)
    check_bytes(config, run.configuration_sha256, "Configuration")
    check_bytes(table, run.csv_sha256, "CSV")
    check_bytes(features, run.geojson_sha256, "GeoJSON")
    check_candidates(table, features, run.candidate_count)
    pending = [role for role in ("before", "after")
               if getattr(run, role).kind == "unconfirmed" or not getattr(run, role).scene_ids]
    return {"checked_candidates": run.candidate_count, "pending_source_metadata": pending,
            "scope": "consistency only", "database_writes": 0}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("manifest", "before", "after", "config", "table", "features"):
        parser.add_argument(key, type=Path)
    parser.add_argument("--expected", type=int)
    args = parser.parse_args()
    try:
        result = validate(**vars(args))
    except ValidationError as exc:
        parser.error("Manifest field " + ".".join(map(str, exc.errors()[0]["loc"])) + " invalid")
    except (OSError, csv.Error, OverflowError, GEOSException, rasterio.errors.RasterioError):
        parser.error("Unreadable or malformed input")
    except ValueError as exc:
        parser.error(str(exc))
    print(json.dumps(result))


if __name__ == "__main__":
    main()
