from hashlib import sha256
from io import BytesIO

import pytest

from security.authentication.invitation import (
    digest_invitation_token,
    issue_invitation_token,
    verify_invitation_token,
)
from security.evidence.integrity import sha256_stream, verify_sha256_stream


def test_invitation_token_returns_raw_once_and_digest_for_storage():
    raw, stored_digest = issue_invitation_token()
    assert len(raw) >= 40
    assert stored_digest == sha256(raw.encode("ascii")).hexdigest()
    assert verify_invitation_token(raw, stored_digest)
    assert not verify_invitation_token(raw + "x", stored_digest)
    assert not verify_invitation_token(raw, "not-a-digest")


def test_invitation_digest_rejects_invalid_input():
    with pytest.raises(ValueError):
        digest_invitation_token("")
    with pytest.raises(ValueError):
        digest_invitation_token("غير صالح")


def test_evidence_digest_streams_large_content_and_verifies():
    payload = (b"satellite-evidence" * 100_000) + b"end"
    expected = sha256(payload).hexdigest()
    assert sha256_stream(BytesIO(payload), chunk_size=257) == expected
    assert verify_sha256_stream(BytesIO(payload), expected, chunk_size=113)
    assert not verify_sha256_stream(BytesIO(payload), "0" * 64)
    assert not verify_sha256_stream(BytesIO(payload), "invalid")


def test_evidence_digest_rejects_invalid_chunk_size():
    with pytest.raises(ValueError):
        sha256_stream(BytesIO(b"x"), chunk_size=0)
