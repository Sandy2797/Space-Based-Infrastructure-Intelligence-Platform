import pytest
from pydantic import ValidationError

from security.config import SecuritySettings


def _settings(**overrides):
    values = {
        "jwt_secret": "s" * 48,
        "environment": "production",
        "smtp_host": "smtp.example.com",
        "smtp_use_ssl": False,
        "smtp_starttls": False,
    }
    values.update(overrides)
    return SecuritySettings(**values)


def test_production_smtp_rejects_plaintext_transport():
    with pytest.raises(
        ValidationError,
        match="SMTP must use SSL or STARTTLS when configured in production",
    ):
        _settings()


@pytest.mark.parametrize(
    ("smtp_use_ssl", "smtp_starttls"),
    [(True, False), (False, True)],
)
def test_production_smtp_accepts_encrypted_transport(smtp_use_ssl, smtp_starttls):
    settings = _settings(
        smtp_use_ssl=smtp_use_ssl,
        smtp_starttls=smtp_starttls,
    )

    assert settings.smtp_use_ssl is smtp_use_ssl
    assert settings.smtp_starttls is smtp_starttls


def test_development_smtp_may_use_local_plaintext_transport():
    settings = _settings(
        environment="development",
        smtp_use_ssl=False,
        smtp_starttls=False,
    )

    assert settings.environment == "development"
