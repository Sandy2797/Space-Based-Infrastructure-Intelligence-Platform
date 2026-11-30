
import pytest

from pydantic import SecretStr, ValidationError

from security.config import SecuritySettings


TEST_SECRET = "test-only-secret-key-with-at-least-32-bytes"


def test_valid_configuration():
    settings = SecuritySettings(
        jwt_secret=SecretStr(TEST_SECRET),
        environment="test",
        access_token_minutes=15,
    )

    assert settings.environment == "test"
    assert settings.access_token_minutes == 15


def test_short_secret_rejected():
    with pytest.raises(ValidationError):
        SecuritySettings(
            jwt_secret=SecretStr("short"),
        )


def test_invalid_environment_rejected():
    with pytest.raises(ValidationError):
        SecuritySettings(
            jwt_secret=SecretStr(TEST_SECRET),
            environment="unknown",
        )


def test_invalid_token_expiration_rejected():
    with pytest.raises(ValidationError):
        SecuritySettings(
            jwt_secret=SecretStr(TEST_SECRET),
            access_token_minutes=0,
        )


def test_secret_is_masked():
    settings = SecuritySettings(
        jwt_secret=SecretStr(TEST_SECRET),
    )

    assert TEST_SECRET not in repr(settings)
