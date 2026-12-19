import secrets

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from sqlalchemy.orm import Session

from app.api.cases import router as cases_router
from app.cors import configure_dashboard_cors, dashboard_origins
from app.db.database import get_db
from app.main import app
from app.models.user import UserDB
from security.authentication.token import create_access_token


UI = "https://dashboard.example.org"
LOCAL = "http://localhost:5173"
ALLOW = "access-control-allow-origin"


def api(monkeypatch, origins):
    if origins is None:
        monkeypatch.delenv("DASHBOARD_ORIGINS", raising=False)
    else:
        monkeypatch.setenv("DASHBOARD_ORIGINS", origins)
    instance = FastAPI()
    configure_dashboard_cors(instance)
    instance.include_router(cases_router)
    return TestClient(instance)


def preflight(client, origin, method="PATCH", headers="authorization, content-type"):
    return client.options(
        "/api/v1/cases/example/assignment",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": method,
            "Access-Control-Request-Headers": headers,
        },
    )


@pytest.mark.parametrize("value", [None, "", "  "])
def test_default_does_not_grant_cross_origin_access(monkeypatch, value):
    client = api(monkeypatch, value)
    assert ALLOW not in preflight(client, UI).headers
    assert ALLOW not in client.get("/api/v1/cases", headers={"Origin": UI}).headers


@pytest.mark.parametrize("value", [
    "*", "null", "https://*.example.org", "https://example.org/path",
    "https://example.org?query", "https://example.org#fragment",
    "https://user@example.org", "ftp://example.org", "http://localhost:99999",
    UI + ",", UI + ", *",
])
def test_invalid_configuration_fails_at_startup(monkeypatch, value):
    with pytest.raises(ValueError, match="DASHBOARD_ORIGINS"):
        api(monkeypatch, value)


def test_multiple_origins_and_browser_normalization():
    assert dashboard_origins(f" {UI}:443/, {LOCAL}, {UI} ") == [UI, LOCAL]


@pytest.mark.parametrize("method", ["GET", "POST", "PATCH"])
def test_dashboard_preflight(monkeypatch, method):
    client = api(monkeypatch, f"{UI}, {LOCAL}")
    for origin in (UI, LOCAL):
        response = preflight(client, origin, method)
        assert response.status_code == 200
        assert response.headers[ALLOW] == origin
        assert "Origin" in response.headers["vary"]
        assert "authorization" in response.headers["access-control-allow-headers"].lower()
        assert "access-control-allow-credentials" not in response.headers


@pytest.mark.parametrize("other", ["http://localhost:5174", "http://127.0.0.1:5173", "null"])
def test_only_exact_origins_match(monkeypatch, other):
    client = api(monkeypatch, LOCAL)
    response = preflight(client, other)
    assert response.status_code == 400
    assert ALLOW not in response.headers
    assert ALLOW not in client.get("/api/v1/cases", headers={"Origin": other}).headers


def test_preflight_method_and_header_limits(monkeypatch):
    client = api(monkeypatch, UI)
    assert preflight(client, UI, method="DELETE").status_code == 400
    assert preflight(client, UI, headers="X-Unlisted").status_code == 400


def test_dashboard_can_read_authentication_error(monkeypatch):
    client = api(monkeypatch, UI)
    response = client.get("/api/v1/cases", headers={"Origin": UI})
    assert response.status_code == 401
    assert response.headers[ALLOW] == UI
    assert "access-control-allow-credentials" not in response.headers
    assert ALLOW not in client.get("/api/v1/cases").headers


def test_allowed_dashboard_can_read_protected_cases(monkeypatch, isolated_database):
    secret = secrets.token_urlsafe(48)
    monkeypatch.setenv("SECURITY_JWT_SECRET", secret)
    with Session(isolated_database) as db:
        user = UserDB(
            email="dashboard@example.com", hashed_password="unused",
            role="analyst", status="active",
        )
        db.add(user)
        db.commit()
        token = create_access_token(user.id, secret)

    client = api(monkeypatch, UI)
    # Share only the isolated database fixture. Authentication runs as usual.
    client.app.dependency_overrides[get_db] = app.dependency_overrides[get_db]
    response = client.get(
        "/api/v1/cases",
        headers={"Origin": UI, "Authorization": f"Bearer {token}"},
    )
    assert response.status_code == 200
    assert response.json()["items"] == []
    assert response.headers[ALLOW] == UI
    assert "access-control-allow-credentials" not in response.headers
