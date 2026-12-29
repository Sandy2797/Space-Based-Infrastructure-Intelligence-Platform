from typing import Literal

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class SecuritySettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="SECURITY_", env_file=".env", env_file_encoding="utf-8", extra="ignore"
    )
    environment: Literal["development", "test", "production"] = "development"
    jwt_secret: SecretStr
    access_token_minutes: int = Field(default=15, ge=1, le=60)

    smtp_host: str | None = Field(default=None, min_length=1, max_length=255)
    smtp_port: int = Field(default=1025, ge=1, le=65535)
    smtp_username: str | None = Field(default=None, max_length=255)
    smtp_password: SecretStr | None = None
    smtp_from_email: str | None = Field(default=None, max_length=254)
    smtp_use_ssl: bool = False
    smtp_starttls: bool = True
    smtp_timeout_seconds: int = Field(default=10, ge=1, le=60)
    password_reset_url: str | None = Field(default=None, max_length=2048)

    @field_validator("jwt_secret")
    @classmethod
    def validate_jwt_secret(cls, value: SecretStr) -> SecretStr:
        secret = value.get_secret_value()
        if len(secret.encode("utf-8")) < 32:
            raise ValueError("JWT secret must contain at least 32 bytes.")
        if secret != secret.strip():
            raise ValueError("JWT secret cannot have surrounding whitespace.")
        return value

    @model_validator(mode="after")
    def validate_mail_configuration(self):
        if self.smtp_use_ssl and self.smtp_starttls:
            raise ValueError("SMTP SSL and STARTTLS cannot both be enabled.")
        if (
            self.environment == "production"
            and self.smtp_host
            and not (self.smtp_use_ssl or self.smtp_starttls)
        ):
            raise ValueError(
                "SMTP must use SSL or STARTTLS when configured in production."
            )
        if self.smtp_username and not self.smtp_password:
            raise ValueError("SMTP password is required when SMTP username is set.")
        if self.password_reset_url:
            from urllib.parse import urlsplit

            parts = urlsplit(self.password_reset_url)
            if parts.scheme not in {"http", "https"} or not parts.netloc:
                raise ValueError("Password reset URL must be an absolute HTTP(S) URL.")
            if self.environment == "production" and parts.scheme != "https":
                raise ValueError("Password reset URL must use HTTPS in production.")
        return self


def load_security_settings() -> SecuritySettings:
    return SecuritySettings()
