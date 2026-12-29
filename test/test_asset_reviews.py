import hashlib
import json
import secrets

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from shapely.geometry import mapping, box

from app.main import app
from app.models.asset_source import Registry, SourceVersion, SourceDecision, SourceLink
from app.models.infrastructure_asset import InfrastructureAssetDB
from app.models.monitoring_area import MonitoringAreaDB
from scripts.asset_source_fixtures import seed, count
from security.authentication.token import create_access_token

URL = "/api/v1/asset-reviews/area-9"
POST = URL + "/decisions"
BODY = dict(id="node/1", snapshot="a"*64, status="Held", previous=0, evidence="Check identity")


@pytest.fixture
def setup(isolated_database, monkeypatch, tmp_path):
    secret = secrets.token_urlsafe(48)
    monkeypatch.setenv("SECURITY_JWT_SECRET", secret)
    with Session(isolated_database) as db, db.begin():
        seed(db)
        db.add(MonitoringAreaDB(id=9, name="Test", crs="EPSG:4326", geometry=mapping(box(0, 0, 2, 2))))
    path = tmp_path / "test.json"
    path.write_text(json.dumps(dict(format="area9-review-v1", snapshot=BODY["snapshot"], asOf="2026-01-01T00:00:00Z",
        attribution="Fixture", sites=[dict(initial="Held", id="node/1", kind="school", names=["Test"],
        geometry=dict(type="Point", coordinates=[1, 1]))], history=[])))
    monkeypatch.setenv("AREA9_REVIEW_FILE", str(path))
    monkeypatch.setenv("AREA9_REVIEW_SHA256", hashlib.sha256(path.read_bytes()).hexdigest())
    def client(key):
        return TestClient(app, headers={"Authorization": "Bearer " + create_access_token(key, secret)})
    return client, path


def test_missing_and_modified(setup, isolated_database):
    client, file = setup
    admin = client("owner")
    assert admin.get(URL).status_code == 503
    Registry.metadata.create_all(isolated_database)
    file.write_text("{}")
    assert admin.post(POST, json=BODY).status_code == 503


def test_access(setup):
    client, _ = setup
    for user, code in [(TestClient(app), 401), (client("reader"), 403)]:
        assert user.get(URL).status_code == code
        assert user.post(POST, json=BODY).status_code == code


@pytest.mark.parametrize("change", [dict(status="Approved"), dict(evidence="  "),
    dict(reviewer="owner"), dict(previous=True), dict(geometry={})])
def test_invalid(setup, change):
    client, _ = setup
    assert client("owner").post(POST, json=BODY | change).status_code == 422


def test_history(setup, isolated_database):
    client, _ = setup
    Registry.metadata.create_all(isolated_database)
    admin = client("owner")
    for change in [dict(previous=1), dict(id="node/2"), dict(snapshot="b"*64)]:
        assert admin.post(POST, json=BODY | change).status_code == 409
    with Session(isolated_database) as db:
        assert count(db, SourceVersion) == 0
    first = admin.post(POST, json=BODY)
    assert first.status_code == 201
    assert admin.post(POST, json=BODY).status_code == 409
    new = BODY | dict(previous=first.json()["history"][0]["revision"], status="Excluded")
    assert client("operator").post(POST, json=new).status_code == 201
    saved = admin.get(URL)
    assert saved.headers["cache-control"] == "no-store"
    assert [(r["status"], r["reviewer"]) for r in saved.json()["history"]] == [
        ("Held", "owner"), ("Excluded", "operator")]
    with Session(isolated_database) as db:
        assert count(db, SourceVersion) == 1 and count(db, SourceDecision) == 2
        assert count(db, SourceLink) == count(db, InfrastructureAssetDB) == 0
