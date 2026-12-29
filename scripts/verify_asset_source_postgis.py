"""Disposable source registry check. Never create these tables on the shared DB."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
from threading import Barrier

import verify_permit_postgis as sandbox
from verify_permit_postgis import require, say


def exercise(engine):
    from sqlalchemy.orm import Session
    from app.models.asset_source import SourceDecision, SourceLink, SourceVersion
    from app.models.infrastructure_asset import InfrastructureAssetDB
    from app.services.asset_source import register
    from asset_source_fixtures import seed, candidate, approve, clearance, count

    with Session(engine) as db, db.begin():
        area_id = seed(db)
        item = candidate(area_id)
        version_id = approve(db, item)

    gate = Barrier(2, timeout=20)

    def attempt(_):
        with Session(engine) as db, db.begin():
            db.connection().exec_driver_sql("SET LOCAL statement_timeout = '20s'")
            gate.wait()
            return register(db, version_id, actor_id="operator", cleared=clearance(item))

    with ThreadPoolExecutor(max_workers=2) as pool:
        ids = list(pool.map(attempt, range(2)))
    require(ids[0] == ids[1], "Concurrent imports returned different IDs")
    with Session(engine) as db:
        for model in (SourceVersion, SourceDecision, InfrastructureAssetDB, SourceLink):
            require(count(db, model) == 1, "Unexpected count in " + model.__tablename__)
        require(db.get(InfrastructureAssetDB, ids[0]).criticality is None, "Unexpected rating")
    test_review_writes(engine)
    say("PASS: two transactions, one asset, one receipt, unknown criticality.")


def test_review_writes(engine):
    from sqlalchemy.orm import Session
    from shapely.geometry import mapping, box
    from app.api.asset_reviews import Choice, record
    from app.db.spatial import to_storage
    from app.models.asset_source import SourceVersion, SourceDecision, SourceLink
    from app.models.infrastructure_asset import InfrastructureAssetDB
    from app.models.monitoring_area import MonitoringAreaDB
    from asset_source_fixtures import count

    with Session(engine) as db, db.begin():
        db.add(MonitoringAreaDB(id=9, name="Fixture", crs="EPSG:4326",
                                geometry=to_storage(mapping(box(0, 0, 2, 2)), db)))
    data = dict(snapshot="b"*64, asOf="2026-01-01T00:00:00Z", attribution="Fixture",
                sites=[dict(id="node/1", names=["Fixture"], kind="school",
                            geometry=dict(type="Point", coordinates=[1, 1]))])
    choice = Choice(snapshot=data["snapshot"], id="node/1", status="Held",
                    evidence="Review required", previous=0)
    gate = Barrier(2, timeout=20)

    def submit(actor):
        try:
            with Session(engine) as db, db.begin():
                db.connection().exec_driver_sql("SET LOCAL statement_timeout = '20s'")
                gate.wait()
                record(db, data, choice, actor)
            return True
        except ValueError:
            return False

    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = list(pool.map(submit, ("owner", "operator")))
    require(sum(outcomes) == 1, "Expected one saved decision and one conflict")
    with Session(engine) as db:
        require(count(db, SourceDecision) == count(db, SourceVersion) == 2, "Review count")
        require(count(db, SourceLink) == count(db, InfrastructureAssetDB) == 1, "Unexpected import")
    say("PASS: simultaneous reviews retained one decision and created no new asset.")


def main():
    from alembic import command
    from alembic.config import Config
    sys.path.insert(0, str(Path.cwd()))
    cfg = Config("alembic.ini")
    head = sandbox.validate_chain(cfg)
    with sandbox.isolated_database() as target:
        sandbox.configure(*target[:3])
        from app.db.database import engine
        try:
            sandbox.check_target(engine, target)
            command.upgrade(cfg, head)
            command.downgrade(cfg, "e7c4a9b21d63")
            command.upgrade(cfg, head)
            command.check(cfg)
            sandbox.check_target(engine, target)
            exercise(engine)
        finally:
            engine.dispose()
    say("VERIFIED: source registry and cleanup OK")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        sys.exit("Verification incomplete. " + str(exc).replace(sandbox.PASSWORD, "[hidden]")[:900])
