import re

from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Literal
from uuid import UUID, uuid4

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
    model_validator,
)


class EvidenceIntegrityStatus(str, Enum):
    PENDING = "pending"
    VERIFIED = "verified"
    MISMATCH = "mismatch"
    MISSING = "missing"
    ERROR = "error"


class ProcessingEvent(BaseModel):
    """Describes one transformation applied to evidence."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    operation: str = Field(min_length=1, max_length=100)
    version: str = Field(min_length=1, max_length=100)
    processed_at: datetime
    performed_by: str = Field(min_length=1, max_length=100)

    @field_validator("operation", "version", "performed_by")
    @classmethod
    def strip_required_strings(cls, value):
        value = value.strip()

        if not value:
            raise ValueError("Field cannot be empty.")

        return value

    @field_validator("processed_at")
    @classmethod
    def require_utc_timestamp(cls, value):
        if value.tzinfo is None or value.utcoffset() != timedelta(0):
            raise ValueError("Timestamp must be timezone-aware UTC.")

        return value


class EvidenceProvenance(BaseModel):
    """Metadata describing a registered original or derivative file."""

    model_config = ConfigDict(extra="forbid")

    evidence_id: UUID = Field(default_factory=uuid4)

    source_provider: str = Field(min_length=1, max_length=200)
    source_dataset_id: str | None = None
    acquisition_datetime: datetime | None = None

    received_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    file_identifier: str = Field(min_length=1, max_length=200)
    original_filename: str | None = None

    hash_algorithm: Literal["sha256"] = "sha256"
    content_digest: str

    access_classification: str = Field(
        min_length=1,
        max_length=100,
    )

    integrity_status: EvidenceIntegrityStatus = (
        EvidenceIntegrityStatus.PENDING
    )

    parent_evidence_id: UUID | None = None

    processing_version: str | None = None

    processing_history: list[ProcessingEvent] = Field(
        default_factory=list
    )

    registered_by: str = Field(min_length=1, max_length=100)

    @field_validator(
        "source_provider",
        "source_dataset_id",
        "file_identifier",
        "access_classification",
        "processing_version",
        "registered_by",
    )
    @classmethod
    def strip_metadata_strings(cls, value):
        if value is None:
            return value

        value = value.strip()

        if not value:
            raise ValueError("Metadata field cannot be empty.")

        return value

    @field_validator("content_digest")
    @classmethod
    def validate_sha256(cls, value):
        value = value.lower()

        if not re.fullmatch(r"[a-f0-9]{64}", value):
            raise ValueError("Invalid SHA-256 digest.")

        return value

    @field_validator("original_filename")
    @classmethod
    def validate_original_filename(cls, value):
        if value is None:
            return None

        value = value.strip()

        if (
            not value
            or value in (".", "..")
            or "/" in value
            or "\\" in value
            or "\x00" in value
        ):
            raise ValueError("Unsafe original filename.")

        return value

    @field_validator("received_at", "acquisition_datetime")
    @classmethod
    def require_utc_datetime(cls, value):
        if value is not None and (
            value.tzinfo is None
            or value.utcoffset() != timedelta(0)
        ):
            raise ValueError("Datetime must be timezone-aware UTC.")

        return value

    @model_validator(mode="after")
    def validate_derivative(self):
        if self.parent_evidence_id is not None:
            if not self.processing_version:
                raise ValueError(
                    "A derivative requires a processing version."
                )

            if not self.processing_history:
                raise ValueError(
                    "A derivative requires processing history."
                )

        return self

    @property
    def is_derivative(self) -> bool:
        return self.parent_evidence_id is not None