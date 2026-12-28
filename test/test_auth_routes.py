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


def test_authenticated_actors_and_audit(case_id, account, caplog, monitoring_area):
    admin_id, admin = account("admin")
    analyst_id, analyst = account("analyst")
    reviewer_id, reviewer = account("reviewer")
    url = f"{CASES}/{case_id}"
    change = {"reviewer_id": reviewer_id}
    decision = {"decision": "dismiss", "reviewer_id": admin_id}
    grant = f"/api/v1/monitoring-areas/{monitoring_area}/access/{analyst_id}"
    assert client.patch(grant, headers=admin, json={"active": True}).status_code == 200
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


def test_area_scope(case_id, two_monitoring_areas, account, isolated_database, caplog):
    from app.models.area_access import AreaAccessDB
    from app.models.satellite_image import SatelliteImageDB

    area, other = two_monitoring_areas
    actor, admin = account("admin")
    uid, analyst = account("analyst")
    _, outsider = account("analyst")
    rid, reviewer = account("reviewer")
    root = "/api/v1/monitoring-areas"
    grant = f"{root}/{area}/access/{uid}"
    url = f"{CASES}/{case_id}"

    def change(headers, active=True, path=grant):
        return client.patch(path, headers=headers, json={"active": active})

    for headers, code in [({}, 401), (analyst, 403), (reviewer, 403)]:
        assert change(headers).status_code == code
    assert change(admin, path=f"{root}/{area}/access/{rid}").status_code == 409
    assert client.patch(grant, headers=admin, json={
        "active": True, "granted_by_id": uid,
    }).status_code == 422
    assert change(admin, path=f"{root}/{other}/access/{uid}").json()["changed"]
    assert client.get(url, headers=analyst).status_code == 404
    assert client.post(url + "/recompute", headers=analyst).status_code == 404
    page = client.get(CASES, headers=analyst, params={"q": case_id, "limit": 1}).json()
    assert page["total"] == 0 and page["items"] == []

    with caplog.at_level(logging.INFO, logger="security.audit"):
        assert change(admin).json()["changed"]
        assert not change(admin).json()["changed"]
        with Session(isolated_database) as db:
            row = db.get(AreaAccessDB, (uid, area))
            assert row.granted_by_id == actor and row.granted_at
        assert client.get(CASES, headers=analyst).json()["total"] == 1
        assert client.get(url, headers=outsider).status_code == 404
        assert client.get(url, headers=reviewer).status_code == 404
        detail = client.get(url, headers=analyst).json()
        # Even grants in both areas cannot authorize an inconsistent image pair.
        with Session(isolated_database) as db:
            image = db.get(SatelliteImageDB, detail["after_image_id"])
            image.monitoring_area_id = other
            db.commit()
            assert client.get(url, headers=analyst).status_code == 404
            image.monitoring_area_id = area
            db.commit()
        assert change(admin, False).json()["changed"]
        assert not change(admin, False).json()["changed"]
    events = [json.loads(r.message) for r in caplog.records if r.name == "security.audit"]
    assert [e["event_type"] for e in events] == ["area.access_granted", "area.access_revoked"]
    assert all(e["actor_id"] == actor and e["user_id"] == uid for e in events)
    assert client.get(url, headers=analyst).status_code == 404
    assert client.post(url + "/recompute", headers=analyst).status_code == 404
    assert client.get(CASES, headers=analyst).json()["total"] == 0
    assert client.get(url, headers=admin).status_code == 200


def test_suspended_analyst_can_be_revoked(account, monitoring_area, isolated_database):
    _, admin = account("admin")
    uid, analyst = account("analyst")
    path = f"/api/v1/monitoring-areas/{monitoring_area}/access/{uid}"
    assert client.patch(path, headers=admin, json={"active": True}).status_code == 200
    with Session(isolated_database) as db:
        db.get(UserDB, uid).status = "suspended"
        db.commit()
    assert client.get(CASES, headers=analyst).status_code == 401
    assert client.patch(path, headers=admin, json={"active": False}).json()["changed"]
    assert client.patch(path, headers=admin, json={"active": True}).status_code == 409


def test_gis_endpoints_require_authentication_and_enforce_area_grants(
    case_id, monitoring_area, account,
):
    _, admin = account("admin")
    analyst_id, analyst = account("analyst")
    _, outsider = account("analyst")
    reviewer_id, reviewer = account("reviewer")
    _, unassigned_reviewer = account("reviewer")
    root = "/api/v1/monitoring-areas"
    case = client.get(f"{CASES}/{case_id}", headers=admin)
    assert case.status_code == 200, case.text
    image_id = case.json()["before_image_id"]
    detection_id = case.json()["detection_id"]

    protected_reads = [
        "/api/v1/images",
        f"/api/v1/images/{image_id}",
        root,
        f"{root}/{monitoring_area}",
        "/api/v1/infrastructure-assets",
        "/api/v1/detections",
        f"/api/v1/detections/{detection_id}",
    ]
    for path in protected_reads:
        assert client.get(path).status_code == 401, path

    assert client.get(f"{root}/{monitoring_area}", headers=analyst).status_code == 404
    assert client.get(f"/api/v1/images/{image_id}", headers=analyst).status_code == 404
    assert client.get(f"/api/v1/detections/{detection_id}", headers=analyst).status_code == 404
    assert client.post("/api/v1/images", headers=analyst, json={
        "monitoring_area_id": monitoring_area,
        "provider": "test",
        "file_reference": "untrusted.tif",
        "acquired_at": "2026-11-01T10:00:00Z",
        "crs": "EPSG:4326",
        "width": 10,
        "height": 10,
        "band_count": 1,
    }).status_code == 403
    assert client.post(root, headers=analyst, json={
        "name": "Untrusted area",
        "crs": "EPSG:4326",
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[31.0, 30.0], [31.1, 30.0], [31.1, 30.1], [31.0, 30.1], [31.0, 30.0]]],
        },
    }).status_code == 403
    assert client.post("/api/v1/infrastructure-assets", headers=analyst, json={
        "monitoring_area_id": monitoring_area,
        "asset_name": "Untrusted asset",
        "asset_type": "building",
        "criticality": 1,
        "location": {"type": "Point", "coordinates": [31.05, 30.05]},
    }).status_code == 403
    assert client.post("/api/v1/detections", headers=analyst, json={
        "before_image_id": image_id,
        "after_image_id": case.json()["after_image_id"],
        "observed_at": "2026-11-20T08:30:00Z",
        "geometry": {"type": "Point", "coordinates": [31.05, 30.05]},
        "origin_category": "human_made",
        "confidence": 0.9,
        "quality_level": "good",
        "change_type": "construction",
        "model_version": "test-model",
    }).status_code == 403

    grant = f"{root}/{monitoring_area}/access/{analyst_id}"
    assert client.patch(grant, headers=admin, json={"active": True}).status_code == 200
    assert client.get(f"{root}/{monitoring_area}", headers=analyst).status_code == 200
    assert len(client.get(root, headers=analyst).json()) == 1
    assert client.get(f"/api/v1/images/{image_id}", headers=analyst).status_code == 200
    assert len(client.get("/api/v1/images", headers=analyst).json()) == 2
    assert client.get(f"/api/v1/detections/{detection_id}", headers=analyst).status_code == 200
    assert len(client.get("/api/v1/detections", headers=analyst).json()) == 1
    assert client.get("/api/v1/infrastructure-assets", headers=analyst).status_code == 200

    # Reviewers see only image and detection evidence attached to their assigned cases.
    assignment = client.patch(
        f"{CASES}/{case_id}/assignment",
        headers=admin,
        json={"reviewer_id": reviewer_id},
    )
    assert assignment.status_code == 200
    assert client.get(f"/api/v1/images/{image_id}", headers=reviewer).status_code == 200
    assert len(client.get("/api/v1/images", headers=reviewer).json()) == 2
    assert client.get(f"/api/v1/detections/{detection_id}", headers=reviewer).status_code == 200
    assert len(client.get("/api/v1/detections", headers=reviewer).json()) == 1
    assert client.get(root, headers=reviewer).status_code == 403
    assert client.get(f"/api/v1/images/{image_id}", headers=unassigned_reviewer).status_code == 404
    assert client.get(f"/api/v1/detections/{detection_id}", headers=unassigned_reviewer).status_code == 404

    assert client.get(f"{root}/{monitoring_area}", headers=outsider).status_code == 404
    assert client.get(f"/api/v1/images/{image_id}", headers=outsider).status_code == 404
    assert client.get(f"/api/v1/detections/{detection_id}", headers=outsider).status_code == 404
    assert client.get("/api/v1/images", headers=outsider).json() == []

    assert client.patch(grant, headers=admin, json={"active": False}).status_code == 200
    assert client.get(f"/api/v1/images/{image_id}", headers=analyst).status_code == 404
    assert client.get(f"/api/v1/detections/{detection_id}", headers=analyst).status_code == 404
    assert client.get("/api/v1/detections", headers=analyst).json() == []


def test_detection_creation_role_matrix(case_id, account, isolated_database):
    from app.models.detection import DetectionDB
    from app.models.case import CaseDB
    _, admin = account("admin")
    case = client.get(f"{CASES}/{case_id}", headers=admin).json()
    body = {
        "before_image_id": case["before_image_id"],
        "after_image_id": case["after_image_id"],
        "observed_at": "2026-11-21T08:30:00Z",
        "geometry": {"type": "Point", "coordinates": [31.06, 30.06]},
        "origin_category": "human_made", "confidence": 0.8,
        "quality_level": "good", "change_type": "construction",
        "model_version": "auth-matrix",
    }
    for headers, expected in [({}, 401), (account("analyst")[1], 403),
                              (account("reviewer")[1], 403), (admin, 201)]:
        result = client.post("/api/v1/detections", headers=headers, json=body)
        assert result.status_code == expected
        with Session(isolated_database) as db:
            count = 2 if expected == 201 else 1
            assert db.query(DetectionDB).count() == db.query(CaseDB).count() == count
