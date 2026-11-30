import hashlib
import pytest

from security.integrity.hashing import calculate_sha256
from security.integrity.verification import (
    verify_file_integrity,
    IntegrityStatus,
)


def test_sha256_calculation(tmp_path):
    file = tmp_path / "satellite_image.txt"
    file.write_bytes(b"hello world")

    expected = hashlib.sha256(b"hello world").hexdigest()

    assert calculate_sha256(file) == expected


def test_large_file_streaming(tmp_path):
    file = tmp_path / "large_image.bin"
    content = b"A" * (3 * 1024 * 1024)
    file.write_bytes(content)

    expected = hashlib.sha256(content).hexdigest()

    assert calculate_sha256(file, chunk_size=1024) == expected


def test_empty_file_hash(tmp_path):
    file = tmp_path / "empty.bin"
    file.write_bytes(b"")

    expected = hashlib.sha256(b"").hexdigest()

    assert calculate_sha256(file) == expected


def test_invalid_chunk_size(tmp_path):
    file = tmp_path / "image.bin"
    file.write_bytes(b"test")

    with pytest.raises(ValueError):
        calculate_sha256(file, chunk_size=0)


def test_missing_file(tmp_path):
    result = verify_file_integrity(
        tmp_path / "missing.tif",
        "a" * 64,
    )

    assert result.status == IntegrityStatus.MISSING
    assert result.is_verified is False


def test_valid_file_verification(tmp_path):
    file = tmp_path / "image.bin"
    file.write_bytes(b"original image")

    original_hash = calculate_sha256(file)

    result = verify_file_integrity(file, original_hash)

    assert result.status == IntegrityStatus.VERIFIED
    assert result.is_verified is True


def test_modified_file_detection(tmp_path):
    file = tmp_path / "image.bin"
    file.write_bytes(b"original image")

    original_hash = calculate_sha256(file)

    file.write_bytes(b"modified image")

    result = verify_file_integrity(file, original_hash)

    assert result.status == IntegrityStatus.MISMATCH
    assert result.is_verified is False


def test_invalid_expected_hash(tmp_path):
    file = tmp_path / "image.bin"
    file.write_bytes(b"image")

    with pytest.raises(ValueError):
        verify_file_integrity(file, "invalid-hash")
def test_wrong_file_reference_detected(tmp_path):
    registered_file = tmp_path / "registered_image.tif"
    registered_file.write_bytes(b"original registered evidence")

    wrong_file = tmp_path / "different_image.tif"
    wrong_file.write_bytes(b"different evidence")

    registered_hash = calculate_sha256(registered_file)

    result = verify_file_integrity(
        wrong_file,
        registered_hash,
    )

    assert result.status == IntegrityStatus.MISMATCH
    assert result.is_verified is False
    assert result.actual_sha256 == calculate_sha256(wrong_file)