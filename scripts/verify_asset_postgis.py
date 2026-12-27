"""Run from the backend root. Use only a disposable PostGIS database."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import sys
from threading import Barrier

from verify_permit_postgis import (
    PASSWORD, check_target, configure, isolated_database, require, say,
)


def exercise(engine):
    from fastapi import HTTPException
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.api.infrastructure_assets import create_infrastructure_asset
    from app.api.monitoring_areas import create_monitoring_area
    from app.models.infrastructure_asset import InfrastructureAssetDB
    from app.schemas.infrastructure_asset import InfrastructureAssetCreate
    from app.schemas.monitoring_area import MonitoringAreaCreate

    def polygon(ring):
        return {"type": "Polygon", "coordinates": [ring]}

    with Session(engine) as db:
        area = create_monitoring_area(MonitoringAreaCreate(
            name="Temporary asset verification",
            geometry=polygon([[0, 0], [1, 0], [1, 1], [0, 1], [0, 0]]),
        ), db)
    ring = [[0.1, 0.1], [0.2, 0.1], [0.2, 0.2], [0.1, 0.1]]
    gate = Barrier(2, timeout=20)

    def register(reverse):
        asset = InfrastructureAssetCreate(
            monitoring_area_id=area.id,
            asset_name="Sample Campus" if reverse else "SAMPLE   CAMPUS",
            asset_type="university",
            location=polygon(ring[::-1] if reverse else ring),
        )
        with Session(engine) as db:
            db.connection().exec_driver_sql("SET LOCAL statement_timeout = '20s'")
            gate.wait()
            try:
                result = create_infrastructure_asset(asset, db)
            except HTTPException as exc:
                require(exc.status_code == 409, "Unexpected API error")
                return exc.status_code
            require(result.criticality is None, "Unknown criticality changed")
            return 201

    with ThreadPoolExecutor(max_workers=2) as pool:
        require(sorted(pool.map(register, [False, True])) == [201, 409],
                "Expected one creation and one duplicate conflict")
    with Session(engine) as db:
        saved = db.scalars(select(InfrastructureAssetDB).where(
            InfrastructureAssetDB.monitoring_area_id == area.id
        )).one()
        require(saved.criticality is None, "Expected SQL NULL")
    say("PASS: concurrent polygon registration saved one row with NULL criticality.")


def main():
    sys.path.insert(0, str(Path.cwd()))
    from alembic import command
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    cfg = Config("alembic.ini")
    head = ScriptDirectory.from_config(cfg).get_current_head()
    require(bool(head), "Expected a single migration head")
    with isolated_database() as target:
        configure(*target[:3])
        from app.db.database import engine
        try:
            check_target(engine, target)
            command.upgrade(cfg, head)
            check_target(engine, target)
            exercise(engine)
        finally:
            engine.dispose()
    say("VERIFIED: asset checks and cleanup OK")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        sys.exit("Verification incomplete. " + str(exc).replace(PASSWORD, "[hidden]")[:1000])
