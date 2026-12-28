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


def _acquire_bucket_locks(db: Session, bucket_hashes: list[str]) -> None:
    """Serialize requests touching the same buckets for this transaction.

    PostgreSQL uses transaction-scoped advisory locks. Lock identifiers are
    derived from the first 64 bits of the HMAC bucket hashes; collisions only
    cause harmless extra serialization. Sorting prevents lock-order deadlocks.

    SQLite obtains its database write lock when the cleanup DELETE below runs,
    serializing writers before they count. PostgreSQL's default READ COMMITTED
    isolation is required so each count sees transactions that committed while
    this transaction was waiting for its advisory locks.
    """
    dialect = db.get_bind().dialect.name
    if dialect == "postgresql":
        lock_ids = sorted(
            int.from_bytes(bytes.fromhex(value[:16]), byteorder="big", signed=True)
            for value in bucket_hashes
        )
        for lock_id in lock_ids:
            db.execute(select(func.pg_advisory_xact_lock(lock_id)))
    elif dialect == "sqlite":
        # The first write statement in record_password_reset_attempt acquires
        # SQLite's writer lock before any bucket count is performed.
        return
    else:
        raise RuntimeError(
            f"Password-reset rate limiting does not support database dialect: {dialect}"
        )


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

    Call this before performing other database reads or writes in the
    transaction. The caller owns and must commit the transaction.
    """
    current = now or datetime.now(timezone.utc)
    if current.tzinfo is None or current.utcoffset() is None:
        raise ValueError("Rate-limit timestamps must be timezone-aware.")
    current = current.astimezone(timezone.utc)
    cutoff = current - WINDOW

    buckets = (
        ("email", _bucket_hash(secret, "email", email), EMAIL_LIMIT),
        ("ip", _bucket_hash(secret, "ip", client_ip or "unknown"), IP_LIMIT),
    )

    # Acquire both locks before cleanup/count/insert. In PostgreSQL, a
    # concurrent request for either same bucket waits until this transaction
    # commits, then performs its count against the newly committed rows.
    _acquire_bucket_locks(db, [bucket_hash for _, bucket_hash, _ in buckets])

    db.execute(
        delete(PasswordResetRateLimitDB).where(
            PasswordResetRateLimitDB.attempted_at < current - RETENTION
        )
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
