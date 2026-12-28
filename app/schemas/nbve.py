"""Request and response models for the Next-Best-Verification Engine (NBVE)."""

from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field

OriginCategory = Literal["human_made", "natural", "uncertain"]
QualityLevel = Literal["good", "fair", "poor", "unknown"]
ChangeType = Literal["construction", "demolition", "land_disturbance", "other"]
PermitStatus = Literal[
    "matched", "mismatch", "no_record", "insufficient_data", "not_applicable"
]
ActionId = Literal["A1", "A2", "A3", "A4", "A5"]
Band = Literal["high", "medium", "low"]


class NbveInput(BaseModel):
    """Everything the engine may use. Any field can be missing; the engine says so."""

    confidence: float | None = Field(default=None, ge=0, le=1)
    origin_category: OriginCategory | None = None
    quality_level: QualityLevel | None = None
    change_type: ChangeType | None = None
    area_m2: float | None = Field(default=None, ge=0)
    asset_criticality: int | None = Field(default=None, ge=1, le=5)
    asset_distance_m: float | None = Field(default=None, ge=0)
    asset_context_status: Literal[
        "available",
        "no_assets",
    ] | None = None
    permit_status: PermitStatus | None = None
    forecast_risk: float | None = Field(default=None, ge=0, le=1)


class Priority(BaseModel):
    score: float
    band: Band


class Factors(BaseModel):
    E: float  # evidence strength
    U: float  # evidence uncertainty
    I: float  # infrastructure impact
    R: float  # permit review need
    Ur: float  # urgency


class RankedAction(BaseModel):
    action: ActionId
    score: float
    reason: str
    # Older stored JSON has no effort metadata.
    effort: float | None = Field(default=None, ge=0, le=1)
    effort_level: Literal["low", "medium", "high"] | None = None


class ReadyRecommendation(BaseModel):
    status: Literal["ready_for_review"] = "ready_for_review"
    engine_version: str
    priority: Priority
    factors: Factors
    permit_status: PermitStatus
    ranked_actions: list[RankedAction]
    close_call: bool
    flags: list[str]
    unrated_asset_in_range: bool | None = None


class NeedsInfoRecommendation(BaseModel):
    status: Literal["needs_more_information"] = "needs_more_information"
    engine_version: str
    missing: list[str]


Recommendation = Annotated[
    Union[ReadyRecommendation, NeedsInfoRecommendation],
    Field(discriminator="status"),
]
