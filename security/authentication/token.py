from datetime import datetime, timedelta, timezone
from uuid import uuid4

import jwt
from jwt import InvalidTokenError


def validate_secret(secret: str) -> None:
    if not isinstance(secret, str) or len(secret.encode("utf-8")) < 32:
        raise ValueError("JWT secret must contain at least 32 bytes.")


def create_access_token(subject: str, secret: str, expires_minutes: int = 15) -> str:
    validate_secret(secret)
    if not isinstance(subject, str) or not subject.strip():
        raise ValueError("Subject cannot be empty.")
    if not isinstance(expires_minutes, int) or isinstance(expires_minutes, bool) or expires_minutes <= 0:
        raise ValueError("Expiration must be a positive integer.")
    now = datetime.now(timezone.utc)
    payload = {
        "sub": subject.strip(),
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=expires_minutes)).timestamp()),
        "jti": str(uuid4()),
    }
    return jwt.encode(payload, secret, algorithm="HS256")


def decode_access_token(token: str, secret: str) -> dict | None:
    validate_secret(secret)
    if not isinstance(token, str) or not token:
        return None
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=["HS256"],
            options={"require": ["sub", "iat", "exp", "jti"]},
        )
        if not all(isinstance(payload.get(key), str) and payload[key].strip() for key in ("sub", "jti")):
            return None
        return payload
    except InvalidTokenError:
        return None
