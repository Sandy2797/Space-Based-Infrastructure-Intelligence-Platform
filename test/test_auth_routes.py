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


CASES = "/api/v1/cases"
USERS = "/api/v1/users?role=reviewer"
AUTH = "/api/v1/auth"
client = TestClient(app)


@pytest.fixture
def secret(monkeypatch):
    value = secrets.token_urlsafe(48)
    monkeypatch.setenv("SECURITY_JWT_SECRET", value)
    monkeypatch.setenv("SECURITY_ACCESS_TOKEN_MINUTES", "15")
    return value


@pytest.fixture
def account(isolated_database, secret):
    def create(role, password=None):
        with Session(isolated_database) as db:
            user = UserDB(
                email=f"{secrets.token_hex(8)}@example.com",
                hashed_password=hash_password(password) if password else "unused",
                role=role,
                status="active",
            )
            db.add(user)
            db.commit()
            token = create_access_token(user.id, secret)
            return user.id, {"Authorization": f"Bearer {token}"}

    return create


def test_login_me_and_database_changes(account, isolated_database):
    password = secrets.token_urlsafe(24)
    uid, _ = account("admin", password)
    with Session(isolated_database) as db:
        user = db.get(UserDB, uid)
        body = {"email": user.email, "password": password}
        response = client.post(f"{AUTH}/login", json=body)
        assert response.status_code == 200
        data = response.json()
        assert data["expires_in"] == 900
        assert data["user"]["id"] == uid
        assert "hashed_password" not in data["user"]
        headers = {"Authorization": "Bearer " + data["access_token"]}
        assert client.get(f"{AUTH}/me", headers=headers).json() == data["user"]
        assert client.get(USERS, headers=headers).status_code == 200

        user.role = "analyst"
        db.commit()
        assert client.get(USERS, headers=headers).status_code == 403
        for status in ("suspended", "inactive"):
            user.status = status
            db.commit()
            assert client.get(CASES, headers=headers).status_code == 401
            assert client.post(f"{AUTH}/login", json=body).status_code == 401


@pytest.mark.parametrize("method,path", [
    ("GET", USERS), ("GET", CASES), ("GET", CASES + "/example"),
    ("GET", CASES + "/example/history"), ("POST", CASES + "/example/recompute"),
    ("PATCH", CASES + "/example/assignment"), ("POST", CASES + "/example/decision"),
    ("GET", AUTH + "/me"),
])
def test_login_required(method, path):
    response = client.request(method, path)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_reviewer_scope_and_reassignment(case_id, account):
    _, admin = account("admin")
    uid, reviewer = account("reviewer")
    other_id, other = account("reviewer")
    url = f"{CASES}/{case_id}"
    assignment = url + "/assignment"
    assert client.get(url, headers=reviewer).status_code == 404
    assert client.patch(assignment, headers=admin, json={"reviewer_id": uid}).status_code == 200
    for params in ({}, {"assigned_to": "me"}, {"assigned_to": uid}):
        page = client.get(CASES, params=params, headers=reviewer).json()
        assert page["total"] == 1
        assert page["items"][0]["id"] == case_id
    for params in ({}, {"assigned_to": uid}, {"assigned_to": "unassigned"}):
        page = client.get(CASES, params=params, headers=other).json()
        assert page["items"] == [] and page["total"] == 0
    assert client.get(USERS, headers=reviewer).status_code == 403
    assert client.post(url + "/recompute", headers=reviewer).status_code == 403
    change = {"reviewer_id": other_id}
    assert client.patch(assignment, headers=reviewer, json=change).status_code == 403
    assert client.patch(assignment, headers=admin, json=change).status_code == 200
    assert client.get(url, headers=other).status_code == 200
    assert client.get(url, headers=reviewer).status_code == 404
    assert client.get(url + "/history", headers=reviewer).status_code == 404
    assert client.post(url + "/decision", headers=reviewer,
                       json={"decision": "dismiss"}).status_code == 404


def test_authenticated_actors_and_audit(case_id, account, caplog):
    admin_id, admin = account("admin")
    analyst_id, analyst = account("analyst")
    reviewer_id, reviewer = account("reviewer")
    url = f"{CASES}/{case_id}"
    change = {"reviewer_id": reviewer_id}
    decision = {"decision": "dismiss", "reviewer_id": admin_id}
    assert client.get(url, headers=analyst).status_code == 200
    assert client.get(url + "/history", headers=analyst).status_code == 403
    assert client.post(url + "/decision", headers=analyst, json=decision).status_code == 403
    assert client.patch(url + "/assignment", headers=analyst, json=change).status_code == 403
    assert client.post(url + "/recompute", headers=analyst).status_code == 200
    with caplog.at_level(logging.INFO, logger="security.audit"):
        for _ in range(2):
            response = client.patch(url + "/assignment", headers=admin, json=change)
            assert response.status_code == 200
    audit, = [json.loads(r.message) for r in caplog.records if r.name == "security.audit"]
    assert audit["event_type"] == "case.assignment_changed"
    assert audit["actor_id"] == admin_id and audit["case_id"] == case_id
    assert audit["previous_reviewer_id"] is None
    assert audit["new_reviewer_id"] == reviewer_id
    assert client.post(url + "/decision", headers=reviewer, json=decision).status_code == 200
    events = client.get(url + "/history", headers=reviewer).json()["events"]
    assert [(e["type"], e["actor_id"]) for e in events] == [
        ("case_created", None),
        ("recommendation_recomputed", analyst_id),
        ("assignment_changed", admin_id),
        ("decision_recorded", reviewer_id),
    ]
