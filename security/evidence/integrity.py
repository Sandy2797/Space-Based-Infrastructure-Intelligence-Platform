"""Streaming SHA-256 helpers for trusted satellite-evidence ingestion."""

import hmac
import re
from hashlib import sha256
from typing import BinaryIO

_SHA256_PATTERN = re.compile(r"^[0-9a-f]{64}$")
_DEFAULT_CHUNK_SIZE = 1024 * 1024


def sha256_stream(stream: BinaryIO, *, chunk_size: int = _DEFAULT_CHUNK_SIZE) -> str:
    """Hash the remaining bytes in a binary stream without loading it all in memory."""
    if not isinstance(chunk_size, int) or isinstance(chunk_size, bool) or chunk_size < 1:
        raise ValueError("chunk_size must be a positive integer")
    digest = sha256()
    while True:
        chunk = stream.read(chunk_size)
        if not isinstance(chunk, (bytes, bytearray, memoryview)):
            raise TypeError("Evidence stream must return bytes")
        if not chunk:
            break
        digest.update(chunk)
    return digest.hexdigest()


def verify_sha256_stream(
    stream: BinaryIO,
    expected_digest: str,
    *,
    chunk_size: int = _DEFAULT_CHUNK_SIZE,
) -> bool:
    """Fail closed unless the expected lowercase SHA-256 digest matches."""
    if not isinstance(expected_digest, str) or not _SHA256_PATTERN.fullmatch(expected_digest):
        return False
    actual_digest = sha256_stream(stream, chunk_size=chunk_size)
    return hmac.compare_digest(actual_digest, expected_digest)
