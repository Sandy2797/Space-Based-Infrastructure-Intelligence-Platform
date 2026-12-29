"""Proposed issue 11 ingestion boundary. No routes, storage writes or ORM changes."""
from collections.abc import Callable, Mapping
from typing import Annotated, Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, model_validator

Digest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Key = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")]
Count = Annotated[int, Field(gt=0)]
Resolution = Annotated[float, Field(gt=0, allow_inf_nan=False)]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, allow_inf_nan=False)


class Original(Contract):
    image_id: Count
    area_id: Count
    provider: Text
    original_filename: Annotated[str, StringConstraints(pattern=r"^[^/\\:]+\.[tT][iI][fF][fF]?$")]
    object_id: Key
    acquired_at: AwareDatetime | None
    crs_epsg: Count
    width: Count
    height: Count
    pixel_size: tuple[Resolution, Resolution]
    bands: Annotated[tuple[Text, ...], Field(min_length=1)]
    dtype: Text
    nodata: float | None
    nodata_status: Literal["unknown", "absent", "value"]
    sha256: Digest
    usage_restrictions: Text

    @model_validator(mode="after")
    def consistent_metadata(self):
        if (self.nodata_status == "value") != (self.nodata is not None):
            raise ValueError("inconsistent NoData declaration")
        if len(set(self.bands)) != len(self.bands):
            raise ValueError("duplicate bands")
        return self


class Derivative(Contract):
    before_id: Count
    after_id: Count
    before_sha256: Digest
    after_sha256: Digest
    model_version: Text
    configuration_sha256: Digest
    processed_at: AwareDatetime
    derivative_id: Key


def verify_pair(
    product: Derivative,
    catalog: Mapping[int, Original],
    read_digest: Callable[[str], str],
    approved_outputs: frozenset[str],
) -> None:
    """Catalog and digest reader are trusted server dependencies, never request fields."""
    left, right = catalog.get(product.before_id), catalog.get(product.after_id)
    if not left or not right or (left.image_id, right.image_id) != (product.before_id, product.after_id):
        raise ValueError("invalid image reference")
    if left.area_id != right.area_id or left.object_id == right.object_id:
        raise ValueError("incompatible sources")
    if (left.sha256, right.sha256) != (product.before_sha256, product.after_sha256):
        raise ValueError("lineage mismatch")
    if product.derivative_id not in approved_outputs or product.derivative_id in (left.object_id, right.object_id):
        raise ValueError("invalid output reference")
    if not left.acquired_at or not right.acquired_at or not left.acquired_at < right.acquired_at <= product.processed_at:
        raise ValueError("unconfirmed or invalid chronology")
    for image in (left, right):
        try:
            measured = read_digest(image.object_id)
        except (OSError, KeyError):
            raise ValueError("original unavailable") from None
        if measured != image.sha256:
            raise ValueError("original integrity failure")
