from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
from jwt import InvalidTokenError

from security.authorization.rbac import Role


ALGORITHM = "HS256"
DEFAULT_ACCESS_TOKEN_MINUTES = 15


def validate_secret(secret: str) -> None:
    """Require a sufficiently strong signing secret."""

    if not isinstance(secret, str) or len(secret.encode("utf-8")) < 32:
        raise ValueError("JWT secret must contain at least 32 bytes.")


def create_access_token(
    subject: str,
    role: str,
    secret: str,
    expires_minutes: int = DEFAULT_ACCESS_TOKEN_MINUTES,
) -> str:
    """Create a signed JWT access token for a supported role."""

    validate_secret(secret)

    if not isinstance(subject, str) or not subject.strip():
        raise ValueError("Subject cannot be empty.")

    if not isinstance(role, str) or not role.strip():
        raise ValueError("Role cannot be empty.")

    try:
        normalized_role = Role(role.strip()).value
    except ValueError as exc:
        raise ValueError("Unsupported access-token role.") from exc

    if (
        not isinstance(expires_minutes, int)
        or isinstance(expires_minutes, bool)
        or expires_minutes <= 0
    ):
        raise ValueError("Expiration must be a positive integer.")

    now = datetime.now(timezone.utc)

    payload = {
        "sub": subject.strip(),
        "role": normalized_role,
        "iat": int(now.timestamp()),
        "exp": int(
            (now + timedelta(minutes=expires_minutes)).timestamp()
        ),
        "jti": str(uuid4()),
    }

    return jwt.encode(
        payload,
        secret,
        algorithm=ALGORITHM,
    )


def decode_access_token(token: str, secret: str):
    """Verify a JWT and return its claims, or None if invalid."""

    validate_secret(secret)

    if not isinstance(token, str) or not token:
        return None

    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=[ALGORITHM],
            options={
                "require": ["sub", "role", "iat", "exp", "jti"]
            },
        )

        if not all(
            isinstance(payload.get(field), str)
            and payload[field].strip()
            for field in ("sub", "role", "jti")
        ):
            return None

        try:
            Role(payload["role"])
        except ValueError:
            return None

        return payload

    except InvalidTokenError:
        return None
