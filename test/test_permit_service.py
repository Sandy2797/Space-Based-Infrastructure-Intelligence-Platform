"""Synthetic Week 19 scenarios exercised through the storage service."""
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from shapely.geometry import box
from sqlalchemy import func, select, text
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session

from app.models.case import CaseDB, CaseEventDB
from app.models.user import UserDB
from app.models.detection import DetectionDB
from app.models.permit import PermitCheckDB, PermitRecordDB, PermitSourceVersionDB
from app.services import case_service, permit_service as service

DATA = json.loads(Path(__file__).with_name("permit_scenarios.json").read_text())
RECORDS = {r["id"]: r for r in DATA["records"]}


def multi(polygon):
    return {"type": "MultiPolygon", "coordinates": [polygon["coordinates"]]}


def seed(db, case_id, detection_changes, source_changes):
    d = DATA["detection"] | detection_changes
    s = DATA["source"] | source_changes
    detection = db.get(DetectionDB, db.get(CaseDB, case_id).detection_id)
    for field in ("origin_category", "change_type", "footprint", "confidence"):
        setattr(detection, field, d[field])
    detection.observed_at = datetime.fromisoformat(d["observation_date"] + "T11:00:00+00:00")
    now = datetime.now(timezone.utc)
    db.add(PermitSourceVersionDB(
        id="v1", source_key="synthetic", version="1", activities=s["activities"],
        coverage=multi(s["coverage"]), is_complete=s["coverage_complete"],
        coverage_from=date.fromisoformat(s["from"]), coverage_to=date.fromisoformat(s["to"]),
        time_zone="UTC" if s["zone_confirmed"] else "Unknown/Zone",
        refreshed_at=now-timedelta(days=2),
        fresh_until=now+timedelta(days=1 if s["fresh"] else -1),
    ))
    db.flush()
    for key in s["record_ids"]:
        r = RECORDS[key]
        db.add(PermitRecordDB(
            id=key, source_version_id="v1", classification="test", restricted_ref="private",
            boundary=multi(r["geometry"]), activity=r["activity"],
            valid_from=r["valid_from"] and date.fromisoformat(r["valid_from"]),
            valid_to=r["valid_to"] and date.fromisoformat(r["valid_to"]),
        ))
    db.flush()
    return detection


def run_check(db, case_id, allowed=True):
    return service.append_check(db, case_id, version_id="v1",
                                may_search=lambda c, v: allowed and (c, v) == (case_id, "v1"))


def fail_query(monkeypatch):
    monkeypatch.setattr(service, "_candidates", lambda *args: text("SELECT * FROM missing_fixture"))


@pytest.mark.parametrize("name,d,s,status,reason,attempted", DATA["examples"],
                         ids=[row[0] for row in DATA["examples"]])
def test_scenarios(isolated_database, case_id, monkeypatch, name, d, s, status, reason, attempted):
    if reason == "missing_date":
        # The actual detections column rejects null observations.
        assert service._scope(SimpleNamespace(**(DATA["detection"] | d), observed_at=None)).reason == reason
        return
    with Session(isolated_database) as db:
        seed(db, case_id, d, s)
        if not s.get("lookup_available", True):
            fail_query(monkeypatch)
        check = run_check(db, case_id, s.get("authorized", True))
        assert (check.status, check.reason) == (status, reason)
        assert (check.checked_at is not None) == attempted
        assert (check.record_id is not None) == (status in ("matched", "mismatch"))


def test_history_and_rollback(isolated_database, case_id, monkeypatch):
    with Session(isolated_database) as db:
        seed(db, case_id, {}, {})
        assert run_check(db, case_id).status == "matched"
        db.commit()
        fail_query(monkeypatch)
        assert run_check(db, case_id).reason == "lookup_failed"
        db.commit()
        assert run_check(db, case_id, False).reason == "not_authorized"
        db.rollback()
    with Session(isolated_database) as db:
        rows = db.scalars(select(PermitCheckDB).order_by(PermitCheckDB.attempt_no))
        assert [(r.attempt_no, r.status, r.record_id) for r in rows] == [
            (1, "matched", "S1"), (2, "insufficient_data", None)]


def test_missing_permission_and_version(isolated_database, case_id):
    with Session(isolated_database) as db:
        seed(db, case_id, {}, {})
        assert service.append_check(db, case_id).reason == "missing_source"
        denied = service.append_check(db, case_id, version_id="v1")
        assert denied.reason == "not_authorized" and denied.checked_at is None
        assert denied.source_version_id is None
        missing = service.append_check(db, case_id, version_id="absent", may_search=lambda *_: True)
        assert missing.status == "insufficient_data" and missing.source_version_id is None
        assert db.scalar(select(func.count()).select_from(PermitCheckDB)) == 3


def test_local_midnight_and_polygon_fallback(isolated_database, case_id):
    with Session(isolated_database) as db:
        det = seed(db, case_id, {}, {"record_ids": ["S7"]})
        det.geometry, det.footprint = det.footprint, None
        det.observed_at = datetime(2026, 11, 19, 23, tzinfo=timezone.utc)
        db.get(PermitSourceVersionDB, "v1").time_zone = "Africa/Cairo"
        assert run_check(db, case_id).status == "matched"


def test_postgres_query_is_bounded_and_excludes_references():
    query = service._candidates("v1", box(30, 29, 31, 30), True)
    sql = str(query.compile(dialect=postgresql.dialect()))
    assert "ST_Intersects" in sql and "LIMIT" in sql
    assert "restricted_ref" not in sql and "source_version_id" in sql


def test_revoke_and_recheck_without_autoflush(isolated_database, case_id):
    with Session(isolated_database, autoflush=False) as db:
        seed(db, case_id, {}, {})
        assert run_check(db, case_id).status == "matched"
        db.get(PermitSourceVersionDB, "v1").is_complete = False
        assert run_check(db, case_id).reason == "coverage_unknown"
        assert run_check(db, case_id, False).reason == "not_authorized"
        db.commit()
        assert [row.attempt_no for row in db.scalars(
            select(PermitCheckDB).order_by(PermitCheckDB.attempt_no)
        )] == [1, 2, 3]


def _actor(db):
    user = UserDB(email="admin@example.com", role="admin", status="active",
                  hashed_password="unused")
    db.add(user)
    db.flush()
    return user.id


def _search():
    return case_service.PermitSearch("v1", lambda c, v: v == "v1")


@pytest.mark.parametrize("changes,expected", [
    ({}, "matched"),
    ({"record_ids": ["S3"]}, "mismatch"),
    ({"record_ids": []}, "no_record"),
    ({"coverage_complete": False}, "insufficient_data"),
])
def test_case_recompute_and_recheck(isolated_database, case_id, changes, expected):
    with Session(isolated_database, autoflush=False) as db:
        seed(db, case_id, {"confidence": 0.9}, changes)
        case = db.get(CaseDB, case_id)
        actor_id = _actor(db)
        case.status = "in_review"
        case_service.recompute_case(db, case, actor_id=actor_id, search=_search())
        db.commit()
        assert case.status == "in_review"
        assert case.permit_status == case.recommendation["permit_status"] == expected
        assert db.get(PermitCheckDB, (case_id, 1)).status == expected
        assert "private" not in json.dumps(case.recommendation)
        previous = case.recommendation
        case_service.recompute_case(db, case, actor_id=actor_id)
        db.commit()
        assert case.permit_status == case.recommendation["permit_status"] == "insufficient_data"
        assert db.get(PermitCheckDB, (case_id, 2)).reason == "missing_source"
        assert db.get(PermitCheckDB, (case_id, 1)).status == expected
        assert any(e.details["previous_recommendation"] == previous
                   for e in db.scalars(select(CaseEventDB)))


def test_check_survives_missing_confidence_at_creation(isolated_database, case_id):
    with Session(isolated_database, autoflush=False) as db:
        det = seed(db, case_id, {"confidence": None}, {})
        db.delete(db.get(CaseDB, case_id))
        db.flush()
        case = case_service.create_case(db, det, search=_search())
        db.commit()
        assert case.recommendation["status"] == "needs_more_information"
        assert case.priority_score is None and case.band is None
        assert case.permit_status == db.get(PermitCheckDB, (case.id, 1)).status == "matched"


def test_check_and_case_rollback_together(isolated_database, case_id, monkeypatch):
    with Session(isolated_database, autoflush=False) as db:
        seed(db, case_id, {"confidence": 0.9}, {})
        actor_id = _actor(db)
        db.commit()
        case = db.get(CaseDB, case_id)
        prior = (case.permit_status, case.recommendation)
        def fail_ranking(*args, **kwargs):
            assert db.get(PermitCheckDB, (case_id, 1)).status == "matched"
            raise RuntimeError("ranking failed")
        monkeypatch.setattr(case_service, "evaluate", fail_ranking)
        with pytest.raises(RuntimeError, match="ranking failed"):
            case_service.recompute_case(db, case, actor_id=actor_id, search=_search())
        db.rollback()
        assert db.get(PermitCheckDB, (case_id, 1)) is None
        assert (case.permit_status, case.recommendation) == prior
        assert db.scalar(select(func.count()).select_from(CaseEventDB)) == 0
