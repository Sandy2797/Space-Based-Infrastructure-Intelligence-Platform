import csv
import hashlib
import json
from pathlib import Path

import pytest
import rasterio
from rasterio.transform import Affine

from scripts.validate_phase24 import GRID, SIZE, Run, check_candidates, validate


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def export(table, geo, n=1, change=None):
    items = []
    for i in range(n):
        props = dict(component_id=i, pixel_count=2, area_m2=200, change_score=0,
                     confidence=None, origin_category="uncertain", change_type=None, quality_flags=[])
        ring = [[31.6, 30], [31.601, 30], [31.60, 30.001], [31.6, 30]]
        items.append(dict(type="Feature", properties=props,
                          geometry=dict(type="Polygon", coordinates=[ring])))
    from scripts.validate_phase24 import Candidate
    with table.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(Candidate.model_fields))
        writer.writeheader()
        for f in items:
            writer.writerow({**f["properties"], "quality_flags": "[]"})
    if change:
        change(items)
    geo.write_text(json.dumps(dict(type="FeatureCollection", features=items[::-1])))


@pytest.fixture
def batch(tmp_path):
    manifest, a, b, cfg, table, geo = [tmp_path / name for name in
        ("run.json", "early.tif", "late.tif", "config.json", "rows.csv", "result.geojson")]
    cfg.write_text("{}")
    export(table, geo)

    def scene(path, year):
        bands = ["B2", "B3", "B4", "B8"]
        with rasterio.open(path, "w", driver="GTiff", width=SIZE[0], height=SIZE[1],
                           count=4, crs="EPSG:32636", transform=Affine(*GRID),
                           dtype="uint16", nodata=0, sparse_ok=True) as ds:
            ds.descriptions = tuple(bands)
            ds.update_tags(fixture=year)
        return dict(original_filename=path.name, object_id=path.stem, sha256=digest(path),
                    provider="synthetic", usage_restrictions="test", width=SIZE[0], height=SIZE[1],
                    crs="EPSG:32636", transform=GRID, bands=bands, dtype="uint16", nodata=0,
                    kind="single", acquired_at=f"{year}-01-01T00:00:00Z",
                    scene_ids=[str(year)], processing="fixture")

    manifest.write_text(json.dumps(dict(schema_version="24A", area_id=9,
        before=scene(a, 2022), after=scene(b, 2026), processed_at="2026-06-01T00:00:00Z",
        model_version="synthetic", configuration_sha256=digest(cfg), score_units="raw",
        threshold=0, candidate_count=1, csv_sha256=digest(table), geojson_sha256=digest(geo))))
    return manifest, a, b, cfg, table, geo


def edit(batch, **values):
    data = json.loads(batch[0].read_bytes())
    data["before"].update(values)
    batch[0].write_text(json.dumps(data))


def test_read_only(batch):
    original = list(map(digest, batch))
    assert validate(*batch, expected=1) == dict(checked_candidates=1,
        pending_source_metadata=[], scope="consistency only", database_writes=0)
    assert list(map(digest, batch)) == original
    with pytest.raises(ValueError):
        validate(*batch, expected=14243)


def test_unconfirmed(batch):
    edit(batch, kind="unconfirmed", acquired_at=None, scene_ids=[])
    assert validate(*batch)["pending_source_metadata"] == ["before"]


def test_interval(batch):
    edit(batch, kind="composite", acquired_at=None, start_inclusive="2022-01-01T00:00:00Z",
         end_exclusive="2023-01-01T00:00:00Z", reducer="median")
    assert validate(*batch)["checked_candidates"] == 1


@pytest.mark.parametrize("field", [
    dict(acquired_at="2026-02-01T00:00:00Z"), dict(kind="composite"),
    dict(bands=["B4", "B3", "B2"]), dict(bands=["B2", "B2", "B4", "B8"]),
    dict(crs="EPSG:4326"), dict(width=22), dict(transform=[10, 0, 360010, 0, -10, 3336300]),
    dict(nodata=None), dict(dtype="float32"), dict(original_filename="../early.tif"),
    dict(object_id="late"), dict(acquired_at="2022-01-01T00:00:00"),
])
def test_invalid_manifest(batch, field):
    edit(batch, **field)
    with pytest.raises(ValueError):
        validate(*batch)


@pytest.mark.parametrize("i", range(1, 6))
def test_changed_bytes(batch, i):
    with batch[i].open("ab") as stream:
        stream.write(b"!")
    with pytest.raises(ValueError, match="digest"):
        validate(*batch)


@pytest.mark.parametrize("shift", [True, False])
def test_actual_header(batch, shift):
    with rasterio.open(batch[1], "r+") as ds:
        if shift:
            ds.transform = Affine(10, 0, 360010, 0, -10, 3336300)
        else:
            ds.descriptions = ("B4", "B3", "B2", "B8")
    edit(batch, sha256=digest(batch[1]))
    with pytest.raises(ValueError, match="TIFF"):
        validate(*batch)


@pytest.mark.parametrize("change", [
    lambda x: x[0]["properties"].update(area_m2=201),
    lambda x: x[0]["properties"].update(component_id=1),
    lambda x: x[0]["properties"].update(confidence=0),
    lambda x: x[0]["properties"].update(change_score=1),
    lambda x: x[0]["properties"].update(pixel_count=3, area_m2=300),
    lambda x: x[0]["geometry"]["coordinates"][0].pop(),
    lambda x: x[0]["geometry"]["coordinates"][0].__setitem__(1, [30, 31.6]),
    lambda x: x[0]["geometry"].update(coordinates=[[[31.6,30],[31.7,30.1],[31.6,30.1],[31.7,30],[31.6,30]]]),
    lambda x: x.pop(),
])
def test_invalid_features(tmp_path, change):
    table, geo = tmp_path / "a", tmp_path / "b"
    export(table, geo, 2, change)
    with pytest.raises(ValueError):
        check_candidates(table, geo, 2)


@pytest.mark.parametrize("n", [0, 14243])
def test_volume(tmp_path, n):
    table, geo = tmp_path / "a", tmp_path / "b"
    export(table, geo, n)
    assert check_candidates(table, geo, n) == n


def test_duplicate_csv(tmp_path):
    table, geo = tmp_path / "a", tmp_path / "b"
    export(table, geo)
    with table.open("a") as stream:
        stream.write(table.read_text().splitlines()[1] + "\n")
    with pytest.raises(ValueError, match="CSV"):
        check_candidates(table, geo, 1)

def test_documented_manifest():
    path = Path(__file__).resolve().parents[1] / "docs/contracts/phase24.example.json"
    run = Run.model_validate_json(path.read_bytes())
    assert run.before.kind == "unconfirmed" and run.candidate_count == 14243


def test_cli_report(batch, monkeypatch, capsys):
    from scripts.validate_phase24 import main
    monkeypatch.setattr("sys.argv", ["validate", *map(str, batch), "--expected", "1"])
    main()
    assert json.loads(capsys.readouterr().out)["database_writes"] == 0
    batch[-1].unlink()
    with pytest.raises(SystemExit) as stop:
        main()
    assert stop.value.code == 2
