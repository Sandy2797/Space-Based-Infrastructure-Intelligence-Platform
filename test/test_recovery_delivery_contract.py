"""Exercise the real mail formatter with an in-memory transport only."""
import secrets
import smtplib
from urllib.parse import parse_qs, urlsplit

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.models.user import UserDB
from security.authentication.password import hash_password


def test_reset_message_to_session_revocation(isolated_database, monkeypatch, caplog):
    messages = []

    class Capture:
        def __init__(self, *args, **kwargs):
            self.secure = False

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def ehlo(self):
            pass

        def starttls(self, context):
            self.secure = True

        def send_message(self, message):
            assert self.secure
            messages.append(message)

    for key, value in dict(
        ENVIRONMENT="test", JWT_SECRET=secrets.token_urlsafe(48),
        SMTP_HOST="mail.invalid", SMTP_STARTTLS="true", SMTP_USE_SSL="false",
        SMTP_FROM_EMAIL="noreply@example.com",
        PASSWORD_RESET_URL="https://example.com/reset-password",
    ).items():
        monkeypatch.setenv("SECURITY_" + key, value)
    monkeypatch.setattr(smtplib, "SMTP", Capture)
    monkeypatch.setattr(smtplib, "SMTP_SSL", Capture)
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
