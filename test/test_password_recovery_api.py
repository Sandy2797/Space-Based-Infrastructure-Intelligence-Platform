from datetime import timedelta
from hashlib import sha256
import secrets

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.main import app
from app.models.password_reset import PasswordResetTokenDB
from app.models.password_reset_rate_limit import PasswordResetRateLimitDB
from app.models.user import UserDB
from security.authentication.password import hash_password
from security.authentication.password_reset import PASSWORD_RESET_TTL, issue_password_reset_token
from security.authentication.password_reset_tasks import process_password_reset_request
from security.authentication.password_reset_email import send_password_reset_email as real_send_email
from security.authentication.password_reset_rate_limit import _acquire_bucket_locks

AUTH = "/api/v1/auth"
client = TestClient(app)


def _create_user(engine, *, status="active"):
    with Session(engine) as db:
        user = UserDB(
            email=f"{secrets.token_hex(8)}@example.com",
            hashed_password=hash_password("ExistingPassword!2026"),
            role="analyst",
            status=status,
        )
        db.add(user)
        db.commit()
        return user.id, user.email


def test_reset_request_returns_same_generic_response_for_known_and_unknown(
    isolated_database, monkeypatch
):
    monkeypatch.setenv("SECURITY_JWT_SECRET", secrets.token_urlsafe(48))
    monkeypatch.setenv("SECURITY_PASSWORD_RESET_URL", "http://localhost:3000/reset-password")
    sent = []
    monkeypatch.setattr(
        "security.authentication.password_reset_tasks.send_password_reset_email",
        lambda **kwargs: sent.append(kwargs) or True,
    )
    _, email = _create_user(isolated_database)

    known = client.post(f"{AUTH}/password-reset/request", json={"email": email})
    unknown = client.post(
        f"{AUTH}/password-reset/request",
        json={"email": "nobody@example.com"},
    )

    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()
    assert "If an active account matches" in known.json()["message"]
    assert len(sent) == 1
    assert sent[0]["recipient"] == email
    assert sent[0]["token"]


def test_reset_request_stores_only_token_digest_and_sends_link(
    isolated_database, monkeypatch
):
    monkeypatch.setenv("SECURITY_JWT_SECRET", secrets.token_urlsafe(48))
    monkeypatch.setenv("SECURITY_PASSWORD_RESET_URL", "http://localhost:3000/reset-password")
    sent = []
    monkeypatch.setattr(
        "security.authentication.password_reset_tasks.send_password_reset_email",
        lambda **kwargs: sent.append(kwargs) or True,
    )
    user_id, email = _create_user(isolated_database)

    response = client.post(f"{AUTH}/password-reset/request", json={"email": email})
    assert response.status_code == 202
    raw_token = sent[0]["token"]

    with Session(isolated_database) as db:
        row = db.scalar(
            select(PasswordResetTokenDB).where(
                PasswordResetTokenDB.user_id == user_id
            )
        )
        assert row is not None
        assert row.token_hash == sha256(raw_token.encode("ascii")).hexdigest()
        assert raw_token not in row.token_hash
        assert abs((row.expires_at - row.created_at) - PASSWORD_RESET_TTL) < timedelta(seconds=1)


def test_inactive_account_does_not_receive_email(isolated_database, monkeypatch):
    monkeypatch.setenv("SECURITY_JWT_SECRET", secrets.token_urlsafe(48))
    monkeypatch.setenv("SECURITY_PASSWORD_RESET_URL", "http://localhost:3000/reset-password")
    sent = []
    monkeypatch.setattr(
        "security.authentication.password_reset_tasks.send_password_reset_email",
        lambda **kwargs: sent.append(kwargs) or True,
    )
    _, email = _create_user(isolated_database, status="inactive")

    response = client.post(f"{AUTH}/password-reset/request", json={"email": email})
    assert response.status_code == 202
    assert sent == []


def test_email_failure_revokes_unsent_token(isolated_database, monkeypatch):
    monkeypatch.setenv("SECURITY_JWT_SECRET", secrets.token_urlsafe(48))
    monkeypatch.setenv("SECURITY_PASSWORD_RESET_URL", "http://localhost:3000/reset-password")
    monkeypatch.setattr("security.authentication.password_reset_tasks.send_password_reset_email", lambda **kwargs: False)
    user_id, email = _create_user(isolated_database)

    response = client.post(f"{AUTH}/password-reset/request", json={"email": email})
    assert response.status_code == 202
    with Session(isolated_database) as db:
        row = db.scalar(
            select(PasswordResetTokenDB).where(
                PasswordResetTokenDB.user_id == user_id
            )
        )
        assert row is not None and row.revoked_at is not None


def test_failed_older_email_does_not_revoke_newer_reset_token(
    isolated_database, monkeypatch
):
    monkeypatch.setenv("SECURITY_JWT_SECRET", secrets.token_urlsafe(48))
    monkeypatch.setenv("SECURITY_PASSWORD_RESET_URL", "http://localhost:3000/reset-password")
    user_id, email = _create_user(isolated_database)
    newer_token_hashes = []

    def fail_after_newer_request(*, recipient, token, settings):
        # Simulate another request issuing a token while this email attempt fails.
        with Session(isolated_database) as other_db:
            newer = issue_password_reset_token(other_db, user_id)
            assert newer is not None
            newer_token_hashes.append(sha256(newer.token.encode("ascii")).hexdigest())
            other_db.commit()
        return False

    monkeypatch.setattr(
        "security.authentication.password_reset_tasks.send_password_reset_email",
        fail_after_newer_request,
    )

    response = client.post(f"{AUTH}/password-reset/request", json={"email": email})
    assert response.status_code == 202
    assert len(newer_token_hashes) == 1

    with Session(isolated_database) as db:
        rows = db.scalars(
            select(PasswordResetTokenDB).where(
                PasswordResetTokenDB.user_id == user_id
            )
        ).all()
        newer = next(row for row in rows if row.token_hash == newer_token_hashes[0])
        assert newer.revoked_at is None
        assert newer.used_at is None


def test_email_bucket_rate_limit_is_shared_and_response_remains_generic(
    isolated_database, monkeypatch
):
    monkeypatch.setenv("SECURITY_JWT_SECRET", secrets.token_urlsafe(48))
    monkeypatch.setenv("SECURITY_PASSWORD_RESET_URL", "http://localhost:3000/reset-password")
    sent = []
    monkeypatch.setattr(
        "security.authentication.password_reset_tasks.send_password_reset_email",
        lambda **kwargs: sent.append(kwargs) or True,
    )
    _, email = _create_user(isolated_database)

    responses = [
        client.post(f"{AUTH}/password-reset/request", json={"email": email})
        for _ in range(7)
    ]
    assert all(response.status_code == 202 for response in responses)
    assert all(response.json() == responses[0].json() for response in responses)
    assert len(sent) == 5

    with Session(isolated_database) as db:
        assert db.scalar(select(PasswordResetRateLimitDB).where(
            PasswordResetRateLimitDB.bucket_type == "email"
        )) is not None


def test_rate_limit_records_only_hmac_identifiers(isolated_database, monkeypatch):
    monkeypatch.setenv("SECURITY_JWT_SECRET", "A" * 48)
    _, email = _create_user(isolated_database)
    monkeypatch.setattr("security.authentication.password_reset_tasks.send_password_reset_email", lambda **kwargs: True)

    client.post(f"{AUTH}/password-reset/request", json={"email": email})
    with Session(isolated_database) as db:
        rows = db.scalars(select(PasswordResetRateLimitDB)).all()
        assert len(rows) == 2
        assert all(email not in row.bucket_hash for row in rows)
        assert all("testclient" not in row.bucket_hash for row in rows)


def test_smtp_mailer_requires_config_and_never_logs_raw_token(monkeypatch, caplog):
    from security.config import SecuritySettings

    settings = SecuritySettings(
        jwt_secret=secrets.token_urlsafe(48),
    )
    assert real_send_email(
        recipient="person@example.com",
        token="a-very-secret-reset-token",
        settings=settings,
    ) is False
    assert "a-very-secret-reset-token" not in caplog.text



def test_postgresql_rate_limit_locks_are_transaction_scoped_and_sorted():
    class FakeDialect:
        name = "postgresql"

    class FakeBind:
        dialect = FakeDialect()

    class RecordingSession:
        def __init__(self):
            self.statements = []

        def get_bind(self):
            return FakeBind()

        def execute(self, statement):
            self.statements.append(statement)

    db = RecordingSession()
    hashes = [
        "ffffffff00000000" + ("0" * 48),
        "0000000100000000" + ("0" * 48),
    ]

    _acquire_bucket_locks(db, hashes)

    assert len(db.statements) == 2
    compiled = [statement.compile() for statement in db.statements]
    assert all("pg_advisory_xact_lock" in str(item) for item in compiled)
    lock_values = [
        next(iter(item.params.values()))
        for item in compiled
    ]
    expected = sorted(
        int.from_bytes(bytes.fromhex(value[:16]), "big", signed=True)
        for value in hashes
    )
    assert lock_values == expected


def test_sqlite_rate_limit_locking_uses_first_write_transaction():
    class FakeDialect:
        name = "sqlite"

    class FakeBind:
        dialect = FakeDialect()

    class RecordingSession:
        def get_bind(self):
            return FakeBind()

        def execute(self, _statement):
            raise AssertionError("SQLite locking must rely on the first write.")

    _acquire_bucket_locks(
        RecordingSession(),
        ["a" * 64, "b" * 64],
    )


def test_rate_limit_rejects_unsupported_database_dialect():
    class FakeDialect:
        name = "mysql"

    class FakeBind:
        dialect = FakeDialect()

    class RecordingSession:
        def get_bind(self):
            return FakeBind()

    with pytest.raises(RuntimeError, match="does not support database dialect"):
        _acquire_bucket_locks(RecordingSession(), ["a" * 64])



def test_reset_request_schedules_processing_for_known_and_unknown_accounts(
    isolated_database, monkeypatch
):
    monkeypatch.setenv("SECURITY_JWT_SECRET", secrets.token_urlsafe(48))
    scheduled = []
    monkeypatch.setattr(
        "app.api.auth.process_password_reset_request",
        lambda email, allowed: scheduled.append((email, allowed)),
    )
    _, known_email = _create_user(isolated_database)

    known = client.post(
        f"{AUTH}/password-reset/request",
        json={"email": known_email},
    )
    unknown = client.post(
        f"{AUTH}/password-reset/request",
        json={"email": "missing-account@example.com"},
    )

    assert known.status_code == unknown.status_code == 202
    assert known.json() == unknown.json()
    assert scheduled == [
        (known_email, True),
        ("missing-account@example.com", True),
    ]



def test_rate_limited_background_request_skips_account_lookup(monkeypatch):
    def unexpected_session():
        pytest.fail("Rate-limited requests must not query account records.")

    monkeypatch.setattr(
        "security.authentication.password_reset_tasks.SessionLocal",
        unexpected_session,
    )
    process_password_reset_request("account@example.com", allowed=False)
