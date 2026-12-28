"""NBVE configuration: all weights and constants live in config.json, never in code.

Every value is provisional until it is tuned on reviewed cases. The config version is
stored with each recommendation so earlier results stay reproducible.
"""

import json
from functools import lru_cache
from pathlib import Path

from pydantic import BaseModel, Field, model_validator

DEFAULT_CONFIG_PATH = Path(__file__).with_name("config.json")
ACTIONS = ("A1", "A2", "A3", "A4", "A5")
QUALITY_LEVELS = ("good", "fair", "poor", "unknown")
PERMIT_STATUSES = ("matched", "mismatch", "no_record", "insufficient_data", "not_applicable")


class PriorityWeights(BaseModel):
    impact: float = Field(ge=0)
    permit: float = Field(ge=0)
    urgency: float = Field(ge=0)
    evidence: float = Field(ge=0)


class UrgencyWeights(BaseModel):
    area: float = Field(ge=0)
    forecast: float = Field(ge=0)


class NbveConfig(BaseModel):
    version: str = Field(min_length=1)
    quality_factor: dict[str, float]
    permit_need: dict[str, float]
    uncertain_origin_penalty: float = Field(ge=0, le=1)
    uncertain_origin_permit_need: float = Field(ge=0, le=1)
    priority_weights: PriorityWeights
    urgency_weights: UrgencyWeights
    area_cap_m2: float = Field(gt=0)
    missing_area: float = Field(ge=0, le=1)
    near_m: float = Field(ge=0)
    far_m: float = Field(gt=0)
    no_asset_impact: float = Field(ge=0, le=1)
    effort_medium: float = Field(gt=0, le=1)
    effort_high: float = Field(gt=0, le=1)
    effort_penalty: float = Field(ge=0)
    urgency_relief: float = Field(ge=0, le=1)
    effort: dict[str, float]
    band_high: float = Field(ge=0, le=1)
    band_medium: float = Field(ge=0, le=1)
    close_call_margin: float = Field(ge=0)

    @model_validator(mode="after")
    def _check_consistency(self) -> "NbveConfig":
        pw = self.priority_weights
        if abs(pw.impact + pw.permit + pw.urgency + pw.evidence - 1) > 1e-6:
            raise ValueError("priority_weights must sum to 1")
        uw = self.urgency_weights
        if abs(uw.area + uw.forecast - 1) > 1e-6:
            raise ValueError("urgency_weights must sum to 1")
        if self.effort_medium >= self.effort_high:
            raise ValueError("Effort thresholds must increase")
        if any(not 0 <= value <= 1 for value in self.effort.values()):
            raise ValueError("Effort must be between 0 and 1")
        if set(self.effort) != set(ACTIONS):
            raise ValueError("effort must define exactly A1 to A5")
        if set(self.quality_factor) != set(QUALITY_LEVELS):
            raise ValueError("quality_factor must define good, fair, poor and unknown")
        if set(self.permit_need) != set(PERMIT_STATUSES):
            raise ValueError("permit_need must define every permit status")
        if self.far_m <= self.near_m:
            raise ValueError("far_m must be greater than near_m")
        if self.band_high <= self.band_medium:
            raise ValueError("band_high must be greater than band_medium")
        return self


def load_config(path: Path | str | None = None) -> NbveConfig:
    with open(path or DEFAULT_CONFIG_PATH, encoding="utf-8") as f:
        return NbveConfig.model_validate(json.load(f))


@lru_cache(maxsize=1)
def get_default_config() -> NbveConfig:
    return load_config()
