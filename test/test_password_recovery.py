from datetime import datetime, timedelta, timezone
from hashlib import sha256
from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.password_reset import PasswordResetTokenDB
from app.models.user import UserDB
from security.authentication.password import hash_password, verify_password
from security.authentication.password_reset_email import _build_reset_link
from security.authentication.password_reset import (
    PASSWORD_RESET_TTL,
    consume_password_reset_token,
    issue_password_reset_token,
)


def _create_user(engine, *, status="active") -> str:
    with Session(engine) as db:
        user = UserDB(
            email=f"{uuid4().hex}@example.com",
            hashed_password=hash_password("existing-test-password"),
            role="admin",
            status=status,
        )
        db.add(user)
        db.commit()
        return user.id


def test_issue_stores_only_digest_and_expires_after_30_minutes(isolated_database):
    user_id = _create_user(isolated_database)
    now = datetime(2026, 12, 27, 10, 0, tzinfo=timezone.utc)

    with Session(isolated_database) as db:
        issued = issue_password_reset_token(db, user_id, now=now)
        assert issued is not None
        db.commit()

    with Session(isolated_database) as db:
        row = db.scalar(
            select(PasswordResetTokenDB).where(
                PasswordResetTokenDB.user_id == user_id
            )
        )
        assert row is not None
        assert row.token_hash == sha256(issued.token.encode("ascii")).hexdigest()
        assert row.token_hash != issued.token
        assert issued.expires_at == now + PASSWORD_RESET_TTL
        assert row.used_at is None
        assert row.revoked_at is None


def test_unknown_and_non_active_users_do_not_receive_reset_tokens(isolated_database):
    suspended_id = _create_user(isolated_database, status="suspended")
    with Session(isolated_database) as db:
        assert issue_password_reset_token(db, str(uuid4())) is None
        assert issue_password_reset_token(db, suspended_id) is None
        assert db.scalars(select(PasswordResetTokenDB)).all() == []


def test_issuing_new_token_revokes_previous_token(isolated_database):
    user_id = _create_user(isolated_database)
    now = datetime(2026, 12, 27, 10, 0, tzinfo=timezone.utc)

    with Session(isolated_database) as db:
        first = issue_password_reset_token(db, user_id, now=now)
        db.commit()
        second = issue_password_reset_token(db, user_id, now=now + timedelta(minutes=1))
        db.commit()

    with Session(isolated_database) as db:
        assert consume_password_reset_token(
            db, first.token, now=now + timedelta(minutes=2)
        ) is None
        second_user = consume_password_reset_token(
            db, second.token, now=now + timedelta(minutes=2)
        )
        assert second_user is not None
        assert second_user.id == user_id
        db.rollback()


def test_valid_token_is_single_use_and_transactional(isolated_database):
    user_id = _create_user(isolated_database)
    now = datetime(2026, 12, 27, 10, 0, tzinfo=timezone.utc)

    with Session(isolated_database) as db:
        issued = issue_password_reset_token(db, user_id, now=now)
        db.commit()

    with Session(isolated_database) as db:
        user = consume_password_reset_token(db, issued.token, now=now + timedelta(minutes=5))
        assert user is not None and user.id == user_id
        user.hashed_password = hash_password("new-test-password")
        db.commit()

    with Session(isolated_database) as db:
        assert consume_password_reset_token(
            db, issued.token, now=now + timedelta(minutes=6)
        ) is None
        stored = db.get(UserDB, user_id)
        assert verify_password("new-test-password", stored.hashed_password)


def test_expired_token_is_rejected(isolated_database):
    user_id = _create_user(isolated_database)
    now = datetime(2026, 12, 27, 10, 0, tzinfo=timezone.utc)

    with Session(isolated_database) as db:
        issued = issue_password_reset_token(db, user_id, now=now)
        db.commit()

    with Session(isolated_database) as db:
        assert consume_password_reset_token(
            db, issued.token, now=now + PASSWORD_RESET_TTL
        ) is None


def test_invalid_malformed_and_non_ascii_tokens_are_rejected(isolated_database):
    with Session(isolated_database) as db:
        assert consume_password_reset_token(db, "short") is None
        assert consume_password_reset_token(db, "é" * 40) is None
        assert consume_password_reset_token(db, "x" * 64) is None


def test_suspended_account_cannot_consume_existing_reset_token(isolated_database):
    user_id = _create_user(isolated_database)
    with Session(isolated_database) as db:
        issued = issue_password_reset_token(db, user_id)
        db.commit()

    with Session(isolated_database) as db:
        db.get(UserDB, user_id).status = "suspended"
        db.commit()

    with Session(isolated_database) as db:
        assert consume_password_reset_token(db, issued.token) is None


def test_rollback_restores_token_for_atomic_password_change(isolated_database):
    user_id = _create_user(isolated_database)
    with Session(isolated_database) as db:
        issued = issue_password_reset_token(db, user_id)
        db.commit()

    with Session(isolated_database) as db:
        assert consume_password_reset_token(db, issued.token) is not None
        db.rollback()

    with Session(isolated_database) as db:
        assert consume_password_reset_token(db, issued.token) is not None
        db.rollback()


def test_reset_link_uses_frontend_fragment_contract():
    link = _build_reset_link("https://example.com/reset-password", "abcXYZ_123-token")
    assert link == "https://example.com/reset-password#token=abcXYZ_123-token"
    assert "?token=" not in link
