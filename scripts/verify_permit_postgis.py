"""Run from the repository root with the project's Python virtual environment.

Reads only the image ID of space-infra-postgis. All SQL runs in a separate
temporary container with its own storage. Run this file as a separate process.
"""
from contextlib import contextmanager
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys
import time

SOURCE = "space-infra-postgis"
CHAIN = (
    "b8f3c2d91a60", "ff19b93b4b3f", "c2e8fb907a31", "085ea6243c38",
    "d4a7c91e2f60", "dcc51c65136b", "39fd871ba391", "e5b1a7c3d9f2",
    "f2c8d4a1b7e6", "a7d3e9c5b1f4", "b9e4f1a2c6d8", "c6a9d83f421e", "de91b603ad72",
)
PERMIT_HEAD = CHAIN[-1]
PASSWORD = secrets.token_hex(24)


def say(message):
    print(message, flush=True)


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def run(*args, extra_env=None, timeout=60):
    result = subprocess.run(
        args, env={**os.environ, **(extra_env or {})}, stdin=subprocess.DEVNULL,
        encoding="utf-8", errors="replace", capture_output=True, timeout=timeout,
    )
    if result.returncode:
        detail = result.stderr.strip() or result.stdout.strip()
        raise RuntimeError(f"{args[0]} {args[1]} failed: {detail[:900]}")
    return result.stdout.strip()


@contextmanager
def isolated_database():
    image = run("docker", "inspect", "--type", "container", "--format", "{{.Image}}", SOURCE)
    require(re.fullmatch(r"sha256:[a-f0-9]{64}", image), "Unexpected local image ID.")
    tag = secrets.token_hex(8)
    name, user, db = f"gis-check-{tag}", f"runner_{tag}", f"gis_verify_{tag}"
    say(f"Creating temporary container {name} using the local PostGIS image.")
    cid = run("docker", "create", "--pull=never", "--name", name,
              "--publish", "127.0.0.1::5432", "--env", f"POSTGRES_USER={user}",
              "--env", "POSTGRES_DB=postgres", "--env", "POSTGRES_PASSWORD",
              image, extra_env={"POSTGRES_PASSWORD": PASSWORD})
    require(re.fullmatch(r"[0-9a-f]{64}", cid), "Missing temporary container ID.")
    try:
        run("docker", "start", cid)
        binding = run("docker", "port", cid, "5432/tcp")
        match = re.fullmatch(r"127[.]0[.]0[.]1:(\d+)", binding)
        require(match and 0 < int(match[1]) <= 65535 and match[1] not in ("5432", "5433"),
                "Unexpected Docker port mapping. Refusing to connect.")
        port = match[1]
        # Wait for TCP. The temporary server used by initdb listens on a socket only.
        deadline = time.monotonic() + 120
        while True:
            try:
                run("docker", "exec", cid, "pg_isready", "-h", "127.0.0.1",
                    "-U", user, "-d", "postgres", "-t", "2", timeout=10)
                break
            except RuntimeError as exc:
                if time.monotonic() >= deadline or run(
                    "docker", "inspect", "--format", "{{.State.Running}}", cid
                ) != "true":
                    raise RuntimeError(f"Temporary PostGIS did not start. {exc}") from exc
                time.sleep(1)

        def inside(tool, *args):
            return run("docker", "exec", "--env", "PGPASSWORD", cid, tool,
                       "-w", "-h", "127.0.0.1", "-U", user, *args,
                       extra_env={"PGPASSWORD": PASSWORD})

        inside("createdb", "-T", "template0", db)
        inside("psql", "-X", "-v", "ON_ERROR_STOP=1", "-d", db,
               "-c", "CREATE EXTENSION postgis")
        cluster = inside("psql", "-XAt", "-v", "ON_ERROR_STOP=1", "-d", db,
                         "-c", "SELECT system_identifier FROM pg_control_system()")
        require(cluster.isdigit(), "Could not identify the temporary PostgreSQL cluster.")
        yield db, user, port, cluster
    finally:
        # Only remove the exact ID returned by our own docker create.
        try:
            run("docker", "rm", "--force", "--volumes", cid)
        except Exception:
            say(f"CLEANUP FAILED for {name}. Check with: docker ps -a --filter id={cid}")
            say(f"To remove this temporary container only: docker rm -fv {cid}")
            raise
        say("Cleanup OK: removed temporary container and anonymous volumes.")


def configure(db, user, port):
    # Process-local settings. Do not load the project's .env or change PowerShell.
    for key in tuple(os.environ):
        if key.upper().startswith("PG"):
            os.environ.pop(key)
    os.environ.update(
        DB_HOST="127.0.0.1", DB_PORT=port, DB_NAME=db, DB_USER=user, DB_PASSWORD=PASSWORD,
        PYTHON_DOTENV_DISABLED="1", PGCONNECT_TIMEOUT="10",
        DATABASE_URL=f"postgresql+psycopg://{user}:{PASSWORD}@127.0.0.1:{port}/{db}",
    )


def validate_chain(cfg):
    """Pin the permit history and allow only a single linear continuation."""
    from alembic.script import ScriptDirectory
    scripts = ScriptDirectory.from_config(cfg)
    heads = tuple(scripts.get_heads())
    require(len(heads) == 1, f"Expected one migration head, found {heads}")
    ordered = list(reversed(list(scripts.walk_revisions())))
    revisions = tuple(r.revision for r in ordered)
    require(revisions[:len(CHAIN)] == CHAIN, f"History through {PERMIT_HEAD} changed")
    for revision, parent in zip(ordered, (None, *revisions[:-1])):
        require(revision.down_revision == parent and not revision.dependencies,
                f"Nonlinear migration at {revision.revision}")
    require(revisions[-1] == heads[0], "Migration head differs from the linear chain")
    say(f"Chain OK: {len(ordered)} linear migrations, single head {heads[0]}.")
    return heads[0]


def query(conn, sql):
    return [tuple(row) for row in conn.exec_driver_sql(sql)]


def check_target(engine, target):
    db, user, port, cluster = target
    url = engine.url
    require(engine.dialect.name == "postgresql" and url.host == "127.0.0.1"
            and url.port == int(port) and url.database == db and url.username == user,
            "The app did not select the temporary database. Stopping before migration.")
    with engine.connect() as conn:
        identity = query(conn, "SELECT current_database(), current_user, "
                               "system_identifier::text FROM pg_control_system()")
        require(identity == [(db, user, cluster)], "Temporary server identity mismatch.")


def exercise(engine):
    from concurrent.futures import ThreadPoolExecutor
    from datetime import datetime, timedelta, timezone
    from threading import Barrier

    from geoalchemy2.shape import from_shape
    from shapely.geometry import box, MultiPolygon
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from app.models.case import CaseDB
    from app.models.detection import DetectionDB
    from app.models.monitoring_area import MonitoringAreaDB
    from app.models.permit import PermitCheckDB, PermitRecordDB, PermitSourceVersionDB
    from app.models.satellite_image import SatelliteImageDB
    from app.services.permit_service import append_check
    from app.services.case_service import PermitSearch, recompute_case
    from app.models.user import UserDB

    # Synthetic approvals in the disposable runner process only.
    os.environ["PERMIT_APPROVED_VERSION_IDS"] = "covered,edge,empty"
    now = datetime.now(timezone.utc)
    polygon = box(31, 30, 31.01, 30.01)
    with Session(engine) as db, db.begin():
        area = MonitoringAreaDB(name="synthetic", crs="EPSG:4326",
                                geometry=from_shape(box(30, 29, 32, 31), srid=4326))
        db.add(area)
        db.flush()
        images = [SatelliteImageDB(
            monitoring_area_id=area.id, provider="synthetic_test_data",
            file_reference=f"test-{i}.tif", acquired_at=now-timedelta(days=i),
            crs="EPSG:4326", width=128, height=128, band_count=3,
        ) for i in (2, 1)]
        db.add_all(images)
        db.flush()
        db.add(DetectionDB(
            id="test", before_image_id=images[0].id, after_image_id=images[1].id,
            observed_at=now, geometry=from_shape(polygon.centroid, srid=4326),
            footprint=from_shape(polygon, srid=4326), model_version="synthetic",
            origin_category="human_made", change_type="construction",
        ))
        db.flush()
        db.add(CaseDB(id="case", detection_id="test", status="needs_more_information",
                      recommendation={}, permit_status="insufficient_data"))
        for version in ("covered", "empty", "edge"):
            db.add(PermitSourceVersionDB(
                id=version, version=version, source_key="test",
                coverage=from_shape(MultiPolygon([box(30, 29, 32, 31)]), srid=4326),
                coverage_from=now.date(), coverage_to=now.date(), time_zone="UTC",
                refreshed_at=now-timedelta(days=1), fresh_until=now+timedelta(days=1),
                is_complete=True, activities=["construction"],
            ))
        db.flush()
        for version, geom in (("covered", polygon), ("edge", box(31.01, 30, 31.02, 30.01))):
            db.add(PermitRecordDB(
                id=version, source_version_id=version, restricted_ref="test",
                classification="synthetic", activity="construction",
                valid_from=now.date(), valid_to=now.date(),
                boundary=from_shape(MultiPolygon([geom]), srid=4326),
            ))

    gate = Barrier(2, timeout=15)

    def check(version, concurrent=False):
        with Session(engine, autoflush=False) as db, db.begin():
            db.connection().exec_driver_sql("SET LOCAL lock_timeout = '10s'")
            if concurrent:
                gate.wait()
            row = append_check(db, "case", version_id=version, may_search=lambda *_: True)
            return row.attempt_no, row.reason

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = sorted(pool.map(lambda v: check(v, True), ["covered", "covered"]))
    require(results == [(1, "compatible"), (2, "compatible")], "Concurrent check failed")
    require(check("edge") == (3, "boundary_only"), "Boundary check failed")
    require(check("empty") == (4, "complete_no_intersection"), "Complete empty search failed")
    with Session(engine) as db:
        rows = db.scalars(select(PermitCheckDB).order_by(PermitCheckDB.attempt_no))
        require([r.status for r in rows] == [
            "matched", "matched", "insufficient_data", "no_record"
        ], "Unexpected stored history")
    search = PermitSearch("covered", lambda case, version: (case, version) == ("case", "covered"))
    with Session(engine, autoflush=False) as db, db.begin():
        actor = UserDB(email="test@example.com", role="admin", status="active",
                       hashed_password="unused")
        db.add(actor)
        db.flush()
        actor_id = actor.id
        recompute_case(db, db.get(CaseDB, "case"), actor_id=actor_id, search=search)
    with Session(engine, autoflush=False) as db, db.begin():
        case = db.get(CaseDB, "case")
        require(case.permit_status == "matched" and case.priority_score is None and
                case.recommendation["status"] == "needs_more_information",
                "Missing confidence lost the match or produced a ranking")
        db.get(DetectionDB, "test").confidence = 0.9
        recompute_case(db, case, actor_id=actor_id, search=search)
    with Session(engine) as db:
        case = db.get(CaseDB, "case")
        require(case.recommendation["permit_status"] == case.permit_status == "matched"
                and case.priority_score is not None
                and db.get(PermitCheckDB, ("case", 6)).status == "matched",
                "Case, check and ranking disagree")
        from app.api.cases import _single_response
        summary = _single_response(db, case, db.get(UserDB, actor_id))
        require(summary.permit.status == "matched" and summary.permit.record_ref is None
                and summary.permit.checked_at == db.get(PermitCheckDB, ("case", 6)).checked_at
                and summary.permit.checked_at is not None,
                "Case permit summary did not reflect the latest stored attempt")
        from app.models.case import CaseEventDB
        events = db.scalars(select(CaseEventDB).where(
            CaseEventDB.event_type == "permit_check"
        )).all()
        require(sorted(e.details["attempt"] for e in events) == list(range(1, 7)),
                "Missing audit attempts")
        require(sum(e.actor_id == actor_id for e in events) == 2, "Missing audit actor")
        os.environ.pop("PERMIT_APPROVED_VERSION_IDS")
        revoked = _single_response(db, case, db.get(UserDB, actor_id))
        require(revoked.permit.status == "insufficient_data" and revoked.permit.checked_at is None,
                "Revocation failed")
        os.environ["PERMIT_APPROVED_VERSION_IDS"] = "covered"
        db.get(PermitSourceVersionDB, "covered").fresh_until = now - timedelta(seconds=1)
        db.flush()
        expired = _single_response(db, case, db.get(UserDB, actor_id))
        require(expired.recommendation.status == "needs_more_information"
                and expired.permit.status == "insufficient_data", "Expiry failed")
        db.rollback()
    say("PASS: source approval, expiry, revocation and transactional audit")
    say("PASS: stored case permit summary, timestamp and reference redaction")
    say("PASS: case and NBVE consistency with and without confidence")
    say("PASS: concurrent checks, spatial boundaries, empty search and persisted history")


def main():
    sys.path.insert(0, str(Path.cwd()))
    from alembic import command
    from alembic.config import Config
    cfg = Config("alembic.ini")
    head = validate_chain(cfg)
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
    say("VERIFIED: permit service and cleanup OK")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        sys.exit("Verification incomplete. " + str(exc).replace(PASSWORD, "[hidden]")[:1000])
