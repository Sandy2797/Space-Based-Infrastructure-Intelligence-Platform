"""Password-reset token primitives.

This module deliberately does not send email or commit transactions. The API layer
must return the same public response for known and unknown email addresses, apply
rate limits, commit token issuance before sending mail, and complete a password
change in the same transaction that consumes the token and increments the user's
database-backed token_version.
"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import secrets
from uuid import uuid4

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.models.password_reset import PasswordResetTokenDB
from app.models.user import UserDB

PASSWORD_RESET_TTL = timedelta(minutes=30)
_TOKEN_BYTES = 32


@dataclass(frozen=True, slots=True)
class IssuedPasswordResetToken:
    token: str
    expires_at: datetime


def _utc_now(now: datetime | None = None) -> datetime:
    value = now or datetime.now(timezone.utc)
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError("Password reset timestamps must be timezone-aware.")
    return value.astimezone(timezone.utc)


def _digest_token(token: str) -> str | None:
    if not isinstance(token, str) or not 32 <= len(token) <= 512:
        return None
    try:
        encoded = token.encode("ascii")
    except UnicodeEncodeError:
        return None
    return sha256(encoded).hexdigest()


def issue_password_reset_token(
    db: Session,
    user_id: str,
    *,
    now: datetime | None = None,
) -> IssuedPasswordResetToken | None:
    """Issue a token for an active account and revoke older outstanding tokens.

    The caller owns the transaction and must commit before dispatching the email.
    Unknown and non-active users return None; the public API must not reveal that
    distinction.
    """
    user = db.scalar(
        select(UserDB).where(UserDB.id == user_id).with_for_update()
    )
    if user is None or not user.can_authenticate:
        return None

    issued_at = _utc_now(now)
    db.execute(
        update(PasswordResetTokenDB)
        .where(
            PasswordResetTokenDB.user_id == user_id,
            PasswordResetTokenDB.used_at.is_(None),
            PasswordResetTokenDB.revoked_at.is_(None),
        )
        .values(revoked_at=issued_at)
    )

    raw_token = secrets.token_urlsafe(_TOKEN_BYTES)
    expires_at = issued_at + PASSWORD_RESET_TTL
    db.add(
        PasswordResetTokenDB(
            id=str(uuid4()),
            user_id=user_id,
            token_hash=sha256(raw_token.encode("ascii")).hexdigest(),
            expires_at=expires_at,
        )
    )
    db.flush()
    return IssuedPasswordResetToken(token=raw_token, expires_at=expires_at)


def consume_password_reset_token(
    db: Session,
    token: str,
    *,
    now: datetime | None = None,
) -> UserDB | None:
    """Atomically mark a valid token as used and return its active account.

    This function does not commit. The caller must update the password hash,
    increment UserDB.token_version (once the shared migration is integrated),
    and commit all changes together. Roll back the transaction if any part of
    the password change fails.
    """
    token_hash = _digest_token(token)
    if token_hash is None:
        return None

    consumed_at = _utc_now(now)
    active_user_ids = select(UserDB.id).where(UserDB.status == "active")
    statement = (
        update(PasswordResetTokenDB)
        .where(
            PasswordResetTokenDB.token_hash == token_hash,
            PasswordResetTokenDB.used_at.is_(None),
            PasswordResetTokenDB.revoked_at.is_(None),
            PasswordResetTokenDB.expires_at > consumed_at,
            PasswordResetTokenDB.user_id.in_(active_user_ids),
        )
        .values(used_at=consumed_at)
        .returning(PasswordResetTokenDB.user_id)
    )
    user_id = db.scalar(statement)
    if user_id is None:
        return None

    user = db.get(UserDB, user_id)
    if user is None:
        # Keep the transaction uncommitted; the caller should roll it back.
        return None

    db.execute(
        update(PasswordResetTokenDB)
        .where(
            PasswordResetTokenDB.user_id == user_id,
            PasswordResetTokenDB.token_hash != token_hash,
            PasswordResetTokenDB.used_at.is_(None),
            PasswordResetTokenDB.revoked_at.is_(None),
        )
        .values(revoked_at=consumed_at)
    )
    return user
