"""Read stored permit summaries through the existing case access policy."""
import secrets
from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, func, select
from sqlalchemy.orm import Session

from app.main import app
from app.models.area_access import AreaAccessDB
from app.models.case import CaseDB
from app.models.permit import PermitCheckDB
from app.models.user import UserDB
from security.authentication.token import create_access_token

client = TestClient(app)
CASES = "/api/v1/cases"


@pytest.fixture
def snapshot(isolated_database, case_id, monkeypatch):
    key = secrets.token_urlsafe(48)
    monkeypatch.setenv("SECURITY_JWT_SECRET", key)
    users = {}
    with Session(isolated_database) as db:
        for role in ("admin", "analyst", "reviewer"):
            user = UserDB(email=f"{role}@example.com", role=role, status="active",
                          hashed_password="unused")
            db.add(user)
            db.flush()
            token = create_access_token(user.id, key)
            users[role] = user.id, {"Authorization": f"Bearer {token}"}
        case = db.get(CaseDB, case_id)
        url = f"/api/v1/detections/{case.detection_id}/recommendation"
        # A prior attempted search distinguishes stored evidence from a fresh preview.
        case.recommendation = dict(case.recommendation, flags=["Stored snapshot"])
        now = datetime(2026, 11, 21, 12, tzinfo=timezone.utc)
        db.add(PermitCheckDB(case_id=case_id, attempt_no=1, evaluated_at=now,
                             checked_at=now, status="insufficient_data",
                             reason="lookup_failed", rule_version="internal-rule"))
        db.commit()
    return users, f"{CASES}/{case_id}", url


def test_snapshot_read_consistency(snapshot, isolated_database):
    users, detail, url = snapshot
    headers = users["admin"][1]
    statements = []

    def capture(conn, cursor, statement, params, context, many):
        statements.append(statement.lower())

    event.listen(isolated_database, "before_cursor_execute", capture)
    try:
        page = client.get(CASES, headers=headers).json()
        assert sum("permit_checks" in sql for sql in statements) == 1
        item = client.get(detail, headers=headers).json()
        response = client.get(url, headers=headers)
    finally:
        event.remove(isolated_database, "before_cursor_execute", capture)
    assert item == page["items"][0]
    assert item["permit"] == {"status": "insufficient_data", "record_ref": None,
                              "checked_at": "2026-11-21T12:00:00Z"}
    assert response.json() == item["recommendation"]
    assert response.json()["flags"] == ["Stored snapshot"]
    assert "no-store" in response.headers["cache-control"]
    assert "internal-rule" not in str(page) and "lookup_failed" not in str(page)
    assert not any("permit_records" in sql or "permit_source_versions" in sql
                   for sql in statements)
    with Session(isolated_database) as db:
        assert db.scalar(select(func.count()).select_from(PermitCheckDB)) == 1


@pytest.mark.parametrize("role", ["analyst", "reviewer"])
def test_scope_follows_current_grant_or_assignment(
    snapshot, isolated_database, case_id, monitoring_area, role
):
    users, detail, url = snapshot
    uid, headers = users[role]
    for allowed in (False, True, False):
        if allowed:
            with Session(isolated_database) as db:
                if role == "reviewer":
                    db.get(CaseDB, case_id).assigned_reviewer_id = uid
                else:
                    db.add(AreaAccessDB(user_id=uid, monitoring_area_id=monitoring_area,
                                        granted_by_id=users["admin"][0]))
                db.commit()
        assert client.get(CASES, headers=headers).json()["total"] == int(allowed)
        for path in (detail, url):
            result = client.get(path, headers=headers)
            assert result.status_code == (200 if allowed else 404)
            assert ("Stored snapshot" in result.text) == allowed
        if allowed:
            with Session(isolated_database) as db:
                if role == "reviewer":
                    db.get(CaseDB, case_id).assigned_reviewer_id = None
                else:
                    db.delete(db.get(AreaAccessDB, (uid, monitoring_area)))
                db.commit()


def test_preview_excludes_stored_evidence(snapshot, isolated_database):
    users, detail, url = snapshot
    assert client.get(detail).status_code == 401
    preview = client.get(url)
    assert preview.status_code == 200 and "Stored snapshot" not in preview.text
    uid, headers = users["admin"]
    with Session(isolated_database) as db:
        db.get(UserDB, uid).status = "suspended"
        db.commit()
    assert client.get(url, headers=headers).status_code == 401


def test_latest_unattempted_check_clears_time(snapshot, isolated_database, case_id):
    users, detail, url = snapshot
    with Session(isolated_database) as db:
        db.add(PermitCheckDB(case_id=case_id, attempt_no=2, evaluated_at=datetime.now(timezone.utc),
                             status="insufficient_data", reason="not_authorized", rule_version="v1"))
        db.commit()
    headers = users["admin"][1]
    assert client.get(detail, headers=headers).json()["permit"]["checked_at"] is None
    assert client.get(CASES, headers=headers).json()["items"][0]["permit"]["checked_at"] is None
