"""Synthetic contract checks only. No live imagery or database access."""
from datetime import datetime, timezone
from hashlib import sha256

import pytest
from pydantic import ValidationError

from app.services.provenance_contract import Derivative, Original, verify_pair


def when(year):
    return datetime(year, 1, 1, tzinfo=timezone.utc)


@pytest.fixture
def sample():
    data = {"early": b"synthetic-one", "late": b"synthetic-two"}
    originals = {
        i: Original(
            image_id=i, area_id=9, provider="Test", original_filename=key + ".tif",
            object_id=key, acquired_at=when(2020 + i), crs_epsg=32636,
            width=20, height=30, pixel_size=(10.0, 10.0), bands=("B4", "B3", "B2"),
            dtype="uint16", nodata=0.0, nodata_status="value",
            sha256=sha256(data[key]).hexdigest(), usage_restrictions="test only",
        ) for i, key in enumerate(data, 1)
    }
    result = Derivative(
        before_id=1, after_id=2, before_sha256=originals[1].sha256,
        after_sha256=originals[2].sha256, model_version="fixture-v1",
        configuration_sha256=sha256(b"test config").hexdigest(),
        processed_at=when(2023), derivative_id="mask",
    )
    return result, originals, data


def check(result, originals, data):
    verify_pair(result, originals, lambda key: sha256(data[key]).hexdigest(), frozenset({"mask"}))


def test_original_round_trip(sample):
    result, originals, data = sample
    snapshot = data.copy()
    check(*sample)
    assert data == snapshot
    for image in originals.values():
        assert Original.model_validate_json(image.model_dump_json()) == image
    assert Derivative.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize("change", [
    {"acquired_at": when(2021).replace(tzinfo=None)}, {"object_id": "../early"},
    {"object_id": "https://example.org/a"}, {"original_filename": "a/b.tif"},
    {"width": 0}, {"bands": ("B4", "B4")}, {"pixel_size": (0.0, 10.0)},
    {"nodata_status": "unknown"}, {"sha256": "g" * 64}, {"provider": " "},
    {"file_reference": "untrusted"}, {"usage_restrictions": ""},
])
def test_reject_invalid_metadata(sample, change):
    with pytest.raises(ValidationError):
        Original.model_validate({**sample[1][1].model_dump(), **change})


@pytest.mark.parametrize("change", [
    {"after_id": 1}, {"before_id": 7}, {"after_sha256": "0" * 64},
    {"before_sha256": "a" * 64}, {"derivative_id": "unlisted"},
    {"processed_at": when(2021)},
])
def test_reject_invalid_lineage(sample, change):
    result, originals, data = sample
    with pytest.raises(ValueError):
        check(Derivative.model_validate({**result.model_dump(), **change}), originals, data)


@pytest.mark.parametrize("change", [
    {"acquired_at": None}, {"acquired_at": when(2020)}, {"area_id": 10},
    {"object_id": "early"}, {"image_id": 3},
])
def test_source_pair_rejected(sample, change):
    _, originals, _ = sample
    originals[2] = Original.model_validate({**originals[2].model_dump(), **change})
    with pytest.raises(ValueError):
        check(*sample)


def test_missing_and_modified_sources(sample):
    sample[2]["early"] += b"!"
    with pytest.raises(ValueError, match="integrity"):
        check(*sample)
    del sample[2]["early"]
    with pytest.raises(ValueError, match="unavailable"):
        check(*sample)
