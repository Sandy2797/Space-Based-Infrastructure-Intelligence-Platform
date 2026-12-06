
import pytest

from datetime import datetime, timezone, timedelta
from uuid import uuid4

from pydantic import ValidationError

from security.integrity.provenance import (
    EvidenceProvenance,
    ProcessingEvent,
)


def create_original():
    return EvidenceProvenance(
        source_provider="Approved Mock Provider",
        source_dataset_id="MOCK-SAT-001",
        acquisition_datetime=datetime(
            2026, 11, 20, 10, 0, tzinfo=timezone.utc
        ),
        received_at=datetime.now(timezone.utc),
        file_identifier="storage-object-001",
        original_filename="satellite_image.tif",
        hash_algorithm="sha256",
        content_digest="a" * 64,
        access_classification="restricted",
        registered_by="test-user-001",
    )


def test_create_original_evidence():
    evidence = create_original()

    assert evidence.evidence_id is not None
    assert evidence.is_derivative is False
    assert evidence.parent_evidence_id is None


def test_sha256_is_normalized():
    evidence = EvidenceProvenance(
        source_provider="Mock Provider",
        file_identifier="file-001",
        original_filename="image.tif",
        content_digest="A" * 64,
        access_classification="restricted",
        registered_by="test-user",
    )

    assert evidence.content_digest == "a" * 64


def test_invalid_sha256_rejected():
    with pytest.raises(ValidationError):
        EvidenceProvenance(
            source_provider="Mock Provider",
            file_identifier="file-002",
            original_filename="image.tif",
            content_digest="invalid",
            access_classification="restricted",
            registered_by="test-user",
        )


def test_unsafe_filename_rejected():
    with pytest.raises(ValidationError):
        EvidenceProvenance(
            source_provider="Mock Provider",
            file_identifier="file-003",
            original_filename="../secret.tif",
            content_digest="a" * 64,
            access_classification="restricted",
            registered_by="test-user",
        )


@pytest.mark.parametrize(
    "filename",
    [
        "bad\nname.tif",
        "bad\u202ename.tif",
        "CON .tif",
        "x" * 256 + ".tif",
    ],
)
def test_control_format_reserved_and_long_filenames_rejected(filename):
    with pytest.raises(ValidationError):
        EvidenceProvenance(
            source_provider="Mock Provider",
            file_identifier="file-006",
            original_filename=filename,
            content_digest="a" * 64,
            access_classification="restricted",
            registered_by="test-user",
        )


def test_naive_datetime_rejected():
    with pytest.raises(ValidationError):
        EvidenceProvenance(
            source_provider="Mock Provider",
            file_identifier="file-004",
            original_filename="image.tif",
            received_at=datetime(2026, 11, 20),
            content_digest="a" * 64,
            access_classification="restricted",
            registered_by="test-user",
        )


def test_valid_derivative():
    original = create_original()

    event = ProcessingEvent(
        operation="crop",
        version="1.0",
        processed_at=datetime.now(timezone.utc),
        performed_by="analyst-001",
    )

    derivative = EvidenceProvenance(
        source_provider=original.source_provider,
        file_identifier="storage-object-002",
        original_filename="processed_image.tif",
        content_digest="b" * 64,
        access_classification="restricted",
        registered_by="analyst-001",
        parent_evidence_id=original.evidence_id,
        processing_version="1.0",
        processing_history=[event],
    )

    assert derivative.is_derivative is True
    assert derivative.parent_evidence_id == original.evidence_id
    assert isinstance(derivative.processing_history, tuple)


def test_derivative_without_history_rejected():
    original = create_original()

    with pytest.raises(ValidationError):
        EvidenceProvenance(
            source_provider="Mock Provider",
            file_identifier="storage-object-003",
            original_filename="processed.tif",
            content_digest="b" * 64,
            access_classification="restricted",
            registered_by="analyst-001",
            parent_evidence_id=original.evidence_id,
            processing_version="1.0",
        )


def test_derivative_without_version_rejected():
    original = create_original()

    event = ProcessingEvent(
        operation="crop",
        version="1.0",
        processed_at=datetime.now(timezone.utc),
        performed_by="analyst-001",
    )

    with pytest.raises(ValidationError):
        EvidenceProvenance(
            source_provider="Mock Provider",
            file_identifier="storage-object-004",
            original_filename="processed.tif",
            content_digest="b" * 64,
            access_classification="restricted",
            registered_by="analyst-001",
            parent_evidence_id=original.evidence_id,
            processing_history=[event],
        )


def test_evidence_cannot_be_its_own_parent():
    evidence_id = uuid4()
    event = ProcessingEvent(
        operation="crop",
        version="1.0",
        processed_at=datetime.now(timezone.utc),
        performed_by="analyst-001",
    )

    with pytest.raises(ValidationError):
        EvidenceProvenance(
            evidence_id=evidence_id,
            source_provider="Mock Provider",
            file_identifier="storage-object-self",
            content_digest="b" * 64,
            access_classification="restricted",
            registered_by="analyst-001",
            parent_evidence_id=evidence_id,
            processing_version="1.0",
            processing_history=[event],
        )


def test_provenance_metadata_is_immutable():
    evidence = create_original()

    with pytest.raises(ValidationError):
        evidence.integrity_status = "verified"


def test_unknown_metadata_rejected():
    with pytest.raises(ValidationError):
        EvidenceProvenance(
            source_provider="Mock Provider",
            file_identifier="storage-object-005",
            original_filename="image.tif",
            content_digest="a" * 64,
            access_classification="restricted",
            registered_by="test-user",
            unknown_field="not allowed",
        )


def test_processing_event_timestamp_must_be_utc():
    with pytest.raises(ValidationError):
        ProcessingEvent(
            operation="crop",
            version="1.0",
            processed_at=datetime(
                2026, 11, 20, 12, 0,
                tzinfo=timezone(timedelta(hours=2)),
            ),
            performed_by="analyst-001",
        )
