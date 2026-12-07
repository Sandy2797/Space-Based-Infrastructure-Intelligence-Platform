import re
import unicodedata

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


_WINDOWS_RESERVED_NAMES = frozenset({
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
})
_INVALID_FILENAME_CHARACTERS = frozenset('<>:"/\\|?*')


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

        if any(unicodedata.category(char).startswith("C") for char in value):
            raise ValueError("Control and formatting characters are not accepted.")

        return value

    @field_validator("processed_at")
    @classmethod
    def require_utc_timestamp(cls, value):
        if value.tzinfo is None or value.utcoffset() != timedelta(0):
            raise ValueError("Timestamp must be timezone-aware UTC.")

        return value


class EvidenceProvenance(BaseModel):
    """Immutable metadata describing a registered original or derivative file."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    evidence_id: UUID = Field(default_factory=uuid4)

    source_provider: str = Field(min_length=1, max_length=200)
    source_dataset_id: str | None = Field(default=None, max_length=200)
    acquisition_datetime: datetime | None = None

    received_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    file_identifier: str = Field(min_length=1, max_length=200)
    original_filename: str | None = Field(default=None, max_length=255)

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

    processing_version: str | None = Field(default=None, max_length=100)

    processing_history: tuple[ProcessingEvent, ...] = Field(
        default_factory=tuple,
        max_length=1000,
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

        if any(unicodedata.category(char).startswith("C") for char in value):
            raise ValueError("Control and formatting characters are not accepted.")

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

        try:
            utf16_length = len(value.encode("utf-16-le")) // 2
        except UnicodeEncodeError as exc:
            raise ValueError("Filename contains invalid characters.") from exc

        if (
            not value
            or utf16_length > 255
            or value != value.strip()
            or value.endswith((".", " "))
            or any(char in _INVALID_FILENAME_CHARACTERS for char in value)
            or any(unicodedata.category(char).startswith("C") for char in value)
        ):
            raise ValueError("Unsafe original filename.")

        # Windows reserves device names even when followed by an extension.
        first_name_part = value.split(".", 1)[0].rstrip(" .").upper()
        if first_name_part in _WINDOWS_RESERVED_NAMES:
            raise ValueError("Reserved original filename.")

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
        if self.parent_evidence_id == self.evidence_id:
            raise ValueError("Evidence cannot be its own parent.")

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
