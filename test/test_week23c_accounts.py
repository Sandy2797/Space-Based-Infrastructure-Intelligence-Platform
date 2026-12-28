"""Integration checks for PRs 41 and 40 using disposable accounts only."""
import json
import logging
import secrets

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.models.user import UserDB
from security.authentication.password import hash_password
from security.authentication.token import create_access_token


@pytest.fixture
def staff(isolated_database, monkeypatch, caplog):
    key = secrets.token_urlsafe(48)
    monkeypatch.setenv("SECURITY_JWT_SECRET", key)
    caplog.set_level(logging.INFO, logger="security.audit")

    def create(role, password=None):
        with Session(isolated_database) as db:
            user = UserDB(email=secrets.token_hex(8) + "@example.com", role=role,
                          status="active", hashed_password=hash_password(password) if password else "unused")
            db.add(user)
            db.commit()
            jwt = create_access_token(user.id, key, token_version=user.token_version)
            return user.id, user.email, {"Authorization": "Bearer " + jwt}

    return create


client = TestClient(app)
auth = "/api/v1/auth"
users = "/api/v1/users"


def events(log, kind):
    return [json.loads(r.message) for r in log.records
            if r.name == "security.audit" and kind in r.message]


def test_password_change_and_session(staff, caplog):
    old, new = secrets.token_urlsafe(24), secrets.token_urlsafe(24)
    uid, email, session = staff("analyst", old)
    url = auth + "/password/change"
    for current, replacement, status in [(old, "short", 422), (old, old, 422), (new, old, 400)]:
        assert client.post(url, headers=session, json={
            "current_password": current, "new_password": replacement}).status_code == status
    assert client.get(auth + "/me", headers=session).status_code == 200
    assert client.post(url, headers=session, json={
        "current_password": old, "new_password": new}).status_code == 200
    assert client.get(auth + "/me", headers=session).status_code == 401
    login = client.post(auth + "/login", json={"email": email, "password": new})
    assert login.status_code == 200 and login.json()["user"]["id"] == uid
    event, = events(caplog, "auth.password.changed")
    assert event["actor_id"] == event["target_id"] == uid
    assert old not in caplog.text and new not in caplog.text


def test_directory_scope_and_projection(staff):
    _, _, admin = staff("admin")
    uid, _, analyst = staff("analyst")
    url = users + "/directory"
    assert client.get(url).status_code == 401
    assert client.get(url, headers=analyst).status_code == 403
    assert client.get(url + "?limit=201", headers=admin).status_code == 422
    row, = client.get(url + "?role=analyst&account_status=active", headers=admin).json()
    assert row["id"] == uid
    assert set(row) == {"id", "email", "role", "status", "created_at", "full_name"}


@pytest.mark.parametrize("field,value,kind", [
    ("status", "suspended", "user.account_status_changed"),
    ("role", "reviewer", "user.role_changed"),
])
def test_admin_changes(staff, caplog, isolated_database, field, value, kind):
    aid, _, admin = staff("admin")
    uid, _, analyst = staff("analyst")

    def change(user, headers, desired):
        return client.patch(f"{users}/{user}/{field}", headers=headers, json={field: desired})

    assert change(aid, admin, value).status_code == 409
    assert change(uid, analyst, value).status_code == 403
    assert change(uid, admin, value).status_code == 200
    assert change(uid, admin, value).status_code == 422
    assert client.get(auth + "/me", headers=analyst).status_code == 401
    with Session(isolated_database) as db:
        user = db.get(UserDB, uid)
        assert getattr(user, field) == value and user.token_version == 1
    event, = events(caplog, kind)
    assert event["actor_id"] == aid and event["target_id"] == uid
    if field == "status":
        assert change(uid, admin, "active").status_code == 200
        assert client.get(auth + "/me", headers=analyst).status_code == 401
