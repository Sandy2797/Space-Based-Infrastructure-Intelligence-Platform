from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt

import pytest

from security.authentication.token import (
    create_access_token,
    decode_access_token,
    ALGORITHM,
)


TEST_SECRET = "test-only-secret-key-with-at-least-32-bytes"
WRONG_SECRET = "another-test-secret-key-with-32-bytes!!"


def test_create_access_token():
    token = create_access_token(
        subject="user-001",
        role="analyst",
        secret=TEST_SECRET,
    )

    assert isinstance(token, str)
    assert len(token.split(".")) == 3


def test_decode_valid_token():
    token = create_access_token(
        "user-001", "analyst", TEST_SECRET
    )

    payload = decode_access_token(token, TEST_SECRET)

    assert payload is not None
    assert payload["sub"] == "user-001"
    assert payload["role"] == "analyst"
    assert "exp" in payload
    assert "iat" in payload
    assert "jti" in payload


def test_wrong_secret_rejected():
    token = create_access_token(
        "user-001", "analyst", TEST_SECRET
    )

    assert decode_access_token(token, WRONG_SECRET) is None


def test_tampered_token_rejected():
    token = create_access_token(
        "user-001", "analyst", TEST_SECRET
    )

    header, payload, signature = token.split(".")

    changed_signature = (
        ("A" if signature[0] != "A" else "B")
        + signature[1:]
    )

    tampered_token = f"{header}.{payload}.{changed_signature}"

    assert decode_access_token(
        tampered_token, TEST_SECRET
    ) is None


def test_expired_token_rejected():
    now = datetime.now(timezone.utc)

    payload = {
        "sub": "user-001",
        "role": "analyst",
        "iat": int((now - timedelta(minutes=5)).timestamp()),
        "exp": int((now - timedelta(minutes=1)).timestamp()),
        "jti": str(uuid4()),
    }

    token = jwt.encode(
        payload,
        TEST_SECRET,
        algorithm=ALGORITHM,
    )

    assert decode_access_token(token, TEST_SECRET) is None


def test_missing_claims_rejected():
    token = jwt.encode(
        {"sub": "user-001"},
        TEST_SECRET,
        algorithm=ALGORITHM,
    )

    assert decode_access_token(token, TEST_SECRET) is None


def test_invalid_secret_rejected():
    with pytest.raises(ValueError):
        create_access_token(
            "user-001", "analyst", "short"
        )


def test_invalid_expiration_rejected():
    with pytest.raises(ValueError):
        create_access_token(
            "user-001", "analyst", TEST_SECRET, 0
        )


def test_empty_subject_rejected():
    with pytest.raises(ValueError):
        create_access_token(
            "", "analyst", TEST_SECRET
        )


def test_malformed_token_rejected():
    assert decode_access_token(
        "this-is-not-a-valid-jwt", TEST_SECRET
    ) is None


def test_unknown_role_rejected_when_creating_token():
    with pytest.raises(ValueError, match="Unsupported access-token role"):
        create_access_token(
            "user-001", "superuser", TEST_SECRET
        )


def test_signed_token_with_unknown_role_rejected():
    now = datetime.now(timezone.utc)
    payload = {
        "sub": "user-001",
        "role": "superuser",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=5)).timestamp()),
        "jti": str(uuid4()),
    }

    token = jwt.encode(
        payload,
        TEST_SECRET,
        algorithm=ALGORITHM,
    )

    assert decode_access_token(token, TEST_SECRET) is None
