
from typing import Literal

from pydantic import (
    SecretStr,
    Field,
    field_validator,
)

from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
)


class SecuritySettings(BaseSettings):
    """Validated security configuration."""

    model_config = SettingsConfigDict(
        env_prefix="SECURITY_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: Literal[
        "development",
        "test",
        "production",
    ] = "development"

    jwt_secret: SecretStr

    access_token_minutes: int = Field(
        default=15,
        ge=1,
        le=60,
    )

    @field_validator("jwt_secret")
    @classmethod
    def validate_jwt_secret(cls, value):
        secret = value.get_secret_value()

        if len(secret.encode("utf-8")) < 32:
            raise ValueError(
                "JWT secret must contain at least 32 bytes."
            )

        if secret != secret.strip():
            raise ValueError(
                "JWT secret cannot have surrounding whitespace."
            )

        return value


def load_security_settings() -> SecuritySettings:
    """Load and validate environment configuration."""

    return SecuritySettings()
