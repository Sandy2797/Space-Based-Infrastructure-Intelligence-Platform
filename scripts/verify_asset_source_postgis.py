"""Disposable source registry check. Never create these tables on the shared DB."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
from threading import Barrier

import verify_permit_postgis as sandbox
from verify_permit_postgis import require, say


def exercise(engine):
    from sqlalchemy.orm import Session
    from app.models.asset_source import Registry, SourceDecision, SourceLink, SourceVersion
    from app.models.infrastructure_asset import InfrastructureAssetDB
    from app.services.asset_source import register
    from asset_source_fixtures import seed, candidate, approve, clearance, count

    Registry.metadata.create_all(engine)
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
    say("PASS: two transactions, one asset, one receipt, unknown criticality.")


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
