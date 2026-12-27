"""Post-response password-reset request processing.

FastAPI BackgroundTasks keeps account lookup, token issuance, and SMTP delivery
off the public request path. This reduces account-enumeration timing differences.
For durable delivery across process crashes, replace this process-local task with
a transactional outbox and worker before operating at production scale.
"""

import logging
from datetime import datetime, timezone
from hashlib import sha256

from sqlalchemy import select, update

from app.db.database import SessionLocal
from app.models.password_reset import PasswordResetTokenDB
from app.models.user import UserDB
from security.authentication.password_reset import issue_password_reset_token
from security.authentication.password_reset_email import send_password_reset_email
from security.config import load_security_settings

logger = logging.getLogger("security.password_reset")


def process_password_reset_request(email: str, allowed: bool) -> None:
    """Look up the account and deliver a reset link after the HTTP response.

    The function intentionally performs no account lookup for rate-limited
    requests. Its result is never returned to the caller.
    """
    if not allowed:
        return

    try:
        with SessionLocal() as db:
            normalized_email = email.strip().lower()
            user = db.scalar(
                select(UserDB).where(UserDB.email == normalized_email)
            )
            if user is None or not user.can_authenticate:
                return

            issued = issue_password_reset_token(db, user.id)
            if issued is None:
                return

            # Persist token before external delivery, preserving the existing
            # rule that a delivered link always refers to a committed token.
            db.commit()

            try:
                settings = load_security_settings()
                delivered = send_password_reset_email(
                    recipient=normalized_email,
                    token=issued.token,
                    settings=settings,
                )
            except Exception as exc:
                logger.error(
                    "Password reset email delivery failed (%s).",
                    type(exc).__name__,
                )
                delivered = False
            if delivered:
                return

            issued_token_hash = sha256(issued.token.encode("ascii")).hexdigest()
            db.execute(
                update(PasswordResetTokenDB)
                .where(
                    PasswordResetTokenDB.user_id == user.id,
                    PasswordResetTokenDB.token_hash == issued_token_hash,
                    PasswordResetTokenDB.used_at.is_(None),
                    PasswordResetTokenDB.revoked_at.is_(None),
                )
                .values(revoked_at=datetime.now(timezone.utc))
            )
            db.commit()
    except Exception as exc:
        logger.error(
            "Password reset background processing failed (%s).",
            type(exc).__name__,
        )
