"""Database-backed, privacy-preserving password-reset request throttling."""

from datetime import datetime, timedelta, timezone
from hashlib import sha256
import hmac
from uuid import uuid4

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models.password_reset_rate_limit import PasswordResetRateLimitDB

WINDOW = timedelta(minutes=15)
RETENTION = timedelta(hours=24)
EMAIL_LIMIT = 5
IP_LIMIT = 20


def _bucket_hash(secret: str, bucket_type: str, value: str) -> str:
    message = f"{bucket_type}:{value.strip().lower()}".encode("utf-8")
    return hmac.new(secret.encode("utf-8"), message, sha256).hexdigest()


def record_password_reset_attempt(
    db: Session,
    *,
    secret: str,
    email: str,
    client_ip: str,
    now: datetime | None = None,
) -> bool:
    """Record both dimensions and return whether both remain under their limits.

    Raw email addresses and IP addresses are never persisted. Because counters
    live in the application database, throttling is shared across API workers.
    The caller owns and must commit the transaction.
    """
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None or current.utcoffset() is None:
        raise ValueError("Rate-limit timestamps must be timezone-aware.")
    current = current.astimezone(timezone.utc)
    cutoff = current - WINDOW

    db.execute(
        delete(PasswordResetRateLimitDB).where(
            PasswordResetRateLimitDB.attempted_at < current - RETENTION
        )
    )

    buckets = (
        ("email", _bucket_hash(secret, "email", email), EMAIL_LIMIT),
        ("ip", _bucket_hash(secret, "ip", client_ip or "unknown"), IP_LIMIT),
    )
    allowed = True
    for bucket_type, bucket_hash, limit in buckets:
        count = db.scalar(
            select(func.count())
            .select_from(PasswordResetRateLimitDB)
            .where(
                PasswordResetRateLimitDB.bucket_type == bucket_type,
                PasswordResetRateLimitDB.bucket_hash == bucket_hash,
                PasswordResetRateLimitDB.attempted_at >= cutoff,
            )
        ) or 0
        if count >= limit:
            allowed = False
        db.add(
            PasswordResetRateLimitDB(
                id=str(uuid4()),
                bucket_type=bucket_type,
                bucket_hash=bucket_hash,
                attempted_at=current,
            )
        )
    db.flush()
    return allowed
