"""Exercise the actual migration in an isolated in-memory database."""
import importlib.util
from datetime import date, datetime, timezone
from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations
from sqlalchemy.exc import IntegrityError

from app.models.permit import PermitCheckDB, PermitRecordDB, PermitSourceVersionDB


def test_permit_storage_roundtrip():
    path = Path(__file__).parents[1] / "migrations/versions/de91b603ad72_permit_storage.py"
    spec = importlib.util.spec_from_file_location("permit_revision", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = sa.create_engine("sqlite://")
    with engine.begin() as db:
        db.exec_driver_sql("PRAGMA foreign_keys=ON")
        db.exec_driver_sql("CREATE TABLE cases (id VARCHAR(36) PRIMARY KEY)")
        db.exec_driver_sql("INSERT INTO cases VALUES ('example')")
        migration.op = Operations(MigrationContext.configure(db))
        migration.upgrade()
        sources, records, checks = (m.__table__ for m in
                                    (PermitSourceVersionDB, PermitRecordDB, PermitCheckDB))
        t = datetime(2026, 1, 1, tzinfo=timezone.utc)
        for sid in ("v1", "v2"):
            db.execute(sources.insert().values(
                id=sid, source_key="synthetic", version=sid, activities=["construction"],
                coverage={}, coverage_from=date(2026, 1, 1), coverage_to=date(2026, 12, 31),
                time_zone="Africa/Cairo", refreshed_at=t, fresh_until=t.replace(year=2027)))
        db.execute(records.insert().values(
            id="r", source_version_id="v1", restricted_ref="fixture",
            boundary={}, classification="restricted"))
        first = dict(case_id="example", attempt_no=1, evaluated_at=t, checked_at=t,
                     source_version_id="v1", record_id="r", status="matched",
                     reason="compatible", rule_version="pilot")
        db.execute(checks.insert().values(**first))
        for changes in (dict(source_version_id="v2"), dict(source_version_id=None),
                        dict(record_id=None), dict(status="no_record"),
                        dict(status="unknown"), dict(attempt_no=0), dict(attempt_no=1),
                        dict(case_id="missing"), dict(checked_at=None)):
            row = dict(first, attempt_no=2)
            row.update(changes)
            with pytest.raises(IntegrityError):
                db.execute(checks.insert().values(**row))
        db.execute(checks.insert().values(**dict(first, attempt_no=2, record_id=None,
                   status="insufficient_data", reason="lookup_failed")))
        assert list(db.scalars(sa.select(checks.c.status).order_by(checks.c.attempt_no))) == [
            "matched", "insufficient_data"]
        with pytest.raises(IntegrityError):
            db.execute(records.delete())
        migration.downgrade()
        assert sa.inspect(db).get_table_names() == ["cases"]
        assert db.exec_driver_sql("SELECT id FROM cases").scalar_one() == "example"
        migration.upgrade()
        assert db.scalar(sa.select(sa.func.count()).select_from(checks)) == 0
