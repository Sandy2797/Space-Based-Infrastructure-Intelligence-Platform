"""Synthetic session-bound store. No production table or migration."""
from dataclasses import asdict

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Column, MetaData, String, Table, create_engine, select
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.main import app
from app.models.case import CaseDB, CaseDecisionDB, CaseEventDB
from app.models.user import UserDB

client = TestClient(app)
metadata = MetaData()
entries = Table(
    "rehearsal_audit", metadata,
    Column("event_key", String, primary_key=True),
    Column("kind", String, nullable=False),
    Column("actor", String, nullable=False),
    Column("case_id", String, nullable=False),
    Column("at", String, nullable=False),
    Column("previous", String),
    Column("current", String),
)


class WriteFailed(Exception):
    pass


class TrialStore:
    def __init__(self, db, fail):
        self.db, self.fail = db, fail

    def stage(self, key, event, **extra):
        self.db.flush()
        self.db.execute(entries.insert().values(
            event_key=key, kind=event.event_type, actor=event.actor_id,
            case_id=event.case_id, at=event.occurred_at.isoformat(), **extra,
        ))
        if self.fail:
            raise WriteFailed()

    def append(self, event):
        assert set(asdict(event)) == {
            "event_type", "occurred_at", "case_id", "actor_id",
            "previous_reviewer_id", "new_reviewer_id",
        }
        row = self.db.new
        change, = [e for e in row if isinstance(e, CaseEventDB) and e.event_type == "assignment_changed"]
        self.stage(change.id, event, previous=event.previous_reviewer_id, current=event.new_reviewer_id)

    def decision(self, event):
        assert event.event_type.value == "case.decision_recorded"
        self.stage(event.target_id, event)


@pytest.mark.usefixtures("case_admin")
@pytest.mark.parametrize("kind", ["assignment", "decision"])
def test_atomic_retry_and_reopen(kind, isolated_database, case_id, monkeypatch, caplog):
    engine = isolated_database
    assert engine.dialect.name == "sqlite"
    metadata.create_all(engine)
    with Session(engine) as db:
        actor = db.scalar(select(UserDB.id).where(UserDB.email == "admin@example.com"))
        reviewer = UserDB(email="synthetic@example.org", role="reviewer",
                          status="active", hashed_password="unused")
        db.add(reviewer)
        db.commit()
        rid = reviewer.id
        original = db.get(CaseDB, case_id).status

    def sessions():
        with Session(engine) as db:
            store = TrialStore(db, fail)
            db.info.update(assignment_audit_store=store, decision_audit_writer=store.decision)
            yield db

    monkeypatch.setitem(app.dependency_overrides, get_db, sessions)
    url = f"/api/v1/cases/{case_id}/{kind}"
    assignment = kind == "assignment"
    def send():
        if assignment:
            return client.patch(url, json={"reviewer_id": rid})
        return client.post(url, json={"decision": "dismiss", "notes": "Private example"})

    caplog.set_level("INFO", logger="security.audit")
    fail = True
    with pytest.raises(WriteFailed):
        send()
    assert not any(r.name == "security.audit" and case_id in r.message for r in caplog.records)
    changes = select(CaseEventDB).where(CaseEventDB.event_type == "assignment_changed")
    with Session(engine) as db:
        case = db.get(CaseDB, case_id)
        assert case.status == original and case.assigned_reviewer_id is None
        assert db.scalar(select(entries)) is None
        assert db.scalar(select(CaseDecisionDB)) is None
        assert db.scalar(changes) is None

    fail = False
    assert send().status_code == 200
    assert send().status_code == (200 if assignment else 409)
    engine.dispose()
    reopened = create_engine(engine.url)
    try:
        with Session(reopened) as db:
            event = db.execute(select(entries)).one()
            assert event.case_id == case_id and event.actor == actor
            case = db.get(CaseDB, case_id)
            if assignment:
                row = db.scalars(changes).one()
                assert event.kind == "case.assignment_changed"
                assert row.actor_id == actor and event.previous is None
                assert event.current == case.assigned_reviewer_id == rid
            else:
                row = db.scalars(select(CaseDecisionDB)).one()
                assert event.kind == "case.decision_recorded"
                assert row.reviewer_id == actor and case.status == "dismissed"
                assert "Private example" not in str(event)
            assert row.id == event.event_key and row.case_id == event.case_id
    finally:
        reopened.dispose()
