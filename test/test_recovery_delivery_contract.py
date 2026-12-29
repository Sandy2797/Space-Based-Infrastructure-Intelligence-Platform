"""Exercise the real mail formatter with an in-memory transport only."""
import secrets
import smtplib
import ssl

import pytest
from sqlalchemy import select
from app.models.password_reset import PasswordResetTokenDB
from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.models.user import UserDB
from security.authentication.password import hash_password


@pytest.mark.parametrize("mode", ["starttls", "implicit", "tls_failure"])
def test_reset_message_to_session_revocation(isolated_database, monkeypatch, caplog, mode):
    implicit = mode == "implicit"
    calls = []

    def verified(context):
        return context.check_hostname and context.verify_mode == ssl.CERT_REQUIRED

    messages = []

    class Capture:
        def __init__(self, *args, **kwargs):
            calls.append("connect")
            self.secure = implicit and verified(kwargs["context"])

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def ehlo(self):
            pass

        def starttls(self, context):
            calls.append("starttls")
            if mode == "tls_failure":
                raise smtplib.SMTPNotSupportedError("TLS unavailable")
            self.secure = verified(context)

        def login(self, username, password):
            assert self.secure
            calls.append("login")

        def send_message(self, message):
            assert self.secure
            calls.append("send")
            messages.append(message)

    for key, value in dict(
        ENVIRONMENT="production", JWT_SECRET=secrets.token_urlsafe(48),
        SMTP_HOST="mail.invalid", SMTP_STARTTLS=str(not implicit), SMTP_USE_SSL=str(implicit),
        SMTP_USERNAME="fixture", SMTP_PASSWORD=secrets.token_urlsafe(24),
        SMTP_FROM_EMAIL="noreply@example.com",
        PASSWORD_RESET_URL="https://example.com/reset-password",
    ).items():
        monkeypatch.setenv("SECURITY_" + key, value)
    def unexpected_transport(*args, **kwargs):
        pytest.fail("Unexpected mail transport or fallback")

    monkeypatch.setattr(smtplib, "SMTP", unexpected_transport if implicit else Capture)
    monkeypatch.setattr(smtplib, "SMTP_SSL", Capture if implicit else unexpected_transport)
    email = "delivery@example.com"
    old, new = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
    with Session(isolated_database) as db:
        db.add(UserDB(email=email, role="analyst", status="active", hashed_password=hash_password(old)))
        db.commit()
    route = "/api/v1/auth/"
    with TestClient(app) as client:
        login = client.post(route + "login", json={"email": email, "password": old})
        headers = {"Authorization": "Bearer " + login.json()["access_token"]}
        assert client.get(route + "me", headers=headers).status_code == 200
        assert client.post(route + "password-reset/request", json={"email": email}).status_code == 202
        if mode == "tls_failure":
            assert calls == ["connect", "starttls"] and not messages
            with Session(isolated_database) as db:
                record = db.scalars(select(PasswordResetTokenDB)).one()
                assert record.revoked_at is not None and record.used_at is None
            assert client.get(route + "me", headers=headers).status_code == 200
            return
        assert calls == ["connect", *([] if implicit else ["starttls"]), "login", "send"]
        message, = messages
        assert message["To"] == email
        url, = [urlsplit(word) for word in message.get_content().split() if word.startswith("https://")]
        assert (url.netloc, url.path, url.query) == ("example.com", "/reset-password", "")
        token, = parse_qs(url.fragment)["token"]
        body = {"token": token, "new_password": new}
        assert client.post(route + "password-reset/confirm", json=body).status_code == 200
        assert client.post(route + "password-reset/confirm", json=body).status_code == 400
        assert client.get(route + "me", headers=headers).status_code == 401
        assert client.post(route + "login", json={"email": email, "password": new}).status_code == 200
        assert not any(value in caplog.text for value in (token, old, new))
