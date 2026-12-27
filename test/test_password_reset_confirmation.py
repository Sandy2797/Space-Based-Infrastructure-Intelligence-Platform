import secrets

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.main import app
from app.models.user import UserDB
from security.authentication.password import hash_password, verify_password
from security.authentication.token import create_access_token

AUTH = "/api/v1/auth"
client = TestClient(app)


def _make_user(engine):
    with Session(engine) as db:
        user = UserDB(
            email=f"{secrets.token_hex(8)}@example.com",
            hashed_password=hash_password("OldPassword!2026"),
            role="analyst",
            status="active",
        )
        db.add(user)
        db.commit()
        return user.id, user.email


def test_password_reset_changes_password_and_invalidates_existing_access_tokens(
    isolated_database, monkeypatch
):
    secret = secrets.token_urlsafe(48)
    monkeypatch.setenv("SECURITY_JWT_SECRET", secret)
    monkeypatch.setenv("SECURITY_PASSWORD_RESET_URL", "http://localhost:3000/reset-password")
    sent = []
    monkeypatch.setattr(
        "security.authentication.password_reset_tasks.send_password_reset_email",
        lambda **kwargs: sent.append(kwargs) or True,
    )
    user_id, email = _make_user(isolated_database)

    old_token = create_access_token(user_id, secret, token_version=0)
    old_headers = {"Authorization": f"Bearer {old_token}"}
    assert client.get(f"{AUTH}/me", headers=old_headers).status_code == 200

    requested = client.post(f"{AUTH}/password-reset/request", json={"email": email})
    assert requested.status_code == 202
    reset_token = sent[0]["token"]

    confirmed = client.post(
        f"{AUTH}/password-reset/confirm",
        json={"token": reset_token, "new_password": "BrandNewPassword!2026"},
    )
    assert confirmed.status_code == 200
    assert "successfully" in confirmed.json()["message"]

    # The old access token still has version zero; the database is now version one.
    assert client.get(f"{AUTH}/me", headers=old_headers).status_code == 401

    with Session(isolated_database) as db:
        user = db.get(UserDB, user_id)
        assert user.token_version == 1
        assert verify_password("BrandNewPassword!2026", user.hashed_password)
        assert not verify_password("OldPassword!2026", user.hashed_password)

    login = client.post(
        f"{AUTH}/login",
        json={"email": email, "password": "BrandNewPassword!2026"},
    )
    assert login.status_code == 200
    new_headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
    assert client.get(f"{AUTH}/me", headers=new_headers).status_code == 200


def test_password_reset_token_is_single_use(isolated_database, monkeypatch):
    secret = secrets.token_urlsafe(48)
    monkeypatch.setenv("SECURITY_JWT_SECRET", secret)
    monkeypatch.setenv("SECURITY_PASSWORD_RESET_URL", "http://localhost:3000/reset-password")
    sent = []
    monkeypatch.setattr(
        "security.authentication.password_reset_tasks.send_password_reset_email",
        lambda **kwargs: sent.append(kwargs) or True,
    )
    _, email = _make_user(isolated_database)
    client.post(f"{AUTH}/password-reset/request", json={"email": email})
    payload = {"token": sent[0]["token"], "new_password": "AnotherStrongPassword!2026"}

    first = client.post(f"{AUTH}/password-reset/confirm", json=payload)
    second = client.post(f"{AUTH}/password-reset/confirm", json=payload)
    assert first.status_code == 200
    assert second.status_code == 400


def test_password_reset_rejects_invalid_tokens_and_weak_passwords(isolated_database):
    invalid = client.post(
        f"{AUTH}/password-reset/confirm",
        json={"token": "x" * 40, "new_password": "StrongPassword!2026"},
    )
    assert invalid.status_code == 400

    weak = client.post(
        f"{AUTH}/password-reset/confirm",
        json={"token": "x" * 40, "new_password": "123456789012345"},
    )
    assert weak.status_code == 422

    minimum_length = client.post(
        f"{AUTH}/password-reset/confirm",
        json={"token": "x" * 40, "new_password": "1234567890123456"},
    )
    # The 16-character password passes schema validation; the dummy token fails.
    assert minimum_length.status_code == 400


def test_password_reset_does_not_change_inactive_account(isolated_database, monkeypatch):
    secret = secrets.token_urlsafe(48)
    monkeypatch.setenv("SECURITY_JWT_SECRET", secret)
    monkeypatch.setenv("SECURITY_PASSWORD_RESET_URL", "http://localhost:3000/reset-password")
    sent = []
    monkeypatch.setattr(
        "security.authentication.password_reset_tasks.send_password_reset_email",
        lambda **kwargs: sent.append(kwargs) or True,
    )
    user_id, email = _make_user(isolated_database)
    with Session(isolated_database) as db:
        db.get(UserDB, user_id).status = "inactive"
        db.commit()

    client.post(f"{AUTH}/password-reset/request", json={"email": email})
    assert sent == []
