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

from app.models.case import CaseDB
from app.models.detection import DetectionDB
from app.models.permit import PermitCheckDB, PermitRecordDB, PermitSourceVersionDB
from app.services import permit_service as service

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
