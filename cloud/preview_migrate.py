"""Initialize the approved preview once, outside the API request path."""
import os

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import text
from sqlalchemy.engine import make_url

from cloud.start import configure


def run():
    url = make_url(os.environ.pop("PILOT_MIGRATION_URL"))
    if (url.username != "pilot_migrate_21k" or url.query.get("sslmode") != "require"
            or url.host != make_url(os.environ["CLOUD_DATABASE_URL"]).host):
        raise RuntimeError("Unexpected migration target")
    os.environ["CLOUD_DATABASE_URL"] = url.render_as_string(hide_password=False)
    configure()
    from app.db.database import engine
    cfg = Config("alembic.ini")
    scripts = ScriptDirectory.from_config(cfg)
    head = scripts.get_current_head()
    print("Migration head", head, flush=True)
    if head != "f031be97a2c4":
        raise RuntimeError("Unexpected revision")
    with engine.begin() as lock:
        if lock.scalar(text("SELECT current_database()")) != "space_infra_pilot":
            raise RuntimeError("Wrong database")
        lock.execute(text("SELECT pg_advisory_xact_lock(21887)"))
        lock.execute(text("SELECT postgis_lib_version()"))
        command.upgrade(cfg, head)
        with engine.begin() as db:
            if db.scalar(text("SELECT version_num FROM alembic_version")) != head:
                raise RuntimeError("Unexpected schema")
            for name in db.scalars(text("SELECT tablename FROM pg_tables WHERE schemaname='public' AND tableowner=current_user")):
                rights = "SELECT" if name == "alembic_version" else "SELECT, INSERT, UPDATE, DELETE"
                table = engine.dialect.identifier_preparer.quote(name)
                db.execute(text(f"GRANT {rights} ON TABLE public.{table} TO pilot_web_21k"))
            for name in db.scalars(text("SELECT sequencename FROM pg_sequences WHERE schemaname='public' AND sequenceowner=current_user")):
                seq = engine.dialect.identifier_preparer.quote(name)
                db.execute(text(f"GRANT USAGE ON SEQUENCE public.{seq} TO pilot_web_21k"))
        print("Pilot schema verified", head)


if __name__ == "__main__":
    run()
