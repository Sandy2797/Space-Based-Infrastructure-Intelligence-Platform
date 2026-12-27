"""Single-service cloud entry point. Only initialize the dedicated pilot DB."""
import os
from sqlalchemy.engine import make_url
from sqlalchemy import text, select
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory


def configure():
    url = make_url(os.environ["CLOUD_DATABASE_URL"])
    if (url.drivername not in {"postgresql", "postgresql+psycopg"}
            or url.database != "space_infra_pilot" or not url.host
            or not url.password or os.getenv("DB_PASSWORD")):
        raise RuntimeError("Dedicated cloud database required")
    os.environ["DATABASE_URL"] = url.set(drivername="postgresql+psycopg").render_as_string(hide_password=False)


def prepare():
    from app.db.database import engine, SessionLocal
    from app.models.user import UserDB
    from security.authentication.password import hash_password
    from security.config import load_security_settings
    from pydantic import EmailStr, TypeAdapter
    load_security_settings()
    cfg = Config("alembic.ini")
    head = ScriptDirectory.from_config(cfg).get_current_head()
    if not head:
        raise RuntimeError("Missing schema head")
    email = os.environ.pop("INITIAL_ADMIN_EMAIL", "")
    password = os.environ.pop("INITIAL_ADMIN_PASSWORD", "")
    with engine.begin() as lock:
        if lock.scalar(text("SELECT current_database()")) != "space_infra_pilot":
            raise RuntimeError("Unexpected target")
        lock.execute(text("SELECT pg_advisory_xact_lock(21887)"))
        with engine.begin() as db:
            db.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
        command.upgrade(cfg, head)
        with SessionLocal.begin() as db:
            if not db.scalar(select(UserDB.id).limit(1)):
                if not 16 <= len(password) <= 1024 or not password.strip():
                    raise RuntimeError("First administrator requires a private 16–1024 character password")
                address = TypeAdapter(EmailStr).validate_python(email)
                db.add(UserDB(email=address, full_name="Platform administrator",
                              hashed_password=hash_password(password), role="admin", status="active"))


def main():
    configure()
    prepare()
    import uvicorn
    from cloud.web import application
    uvicorn.run(application(), host="0.0.0.0", port=int(os.environ["PORT"]),
                access_log=False, proxy_headers=False)


if __name__ == "__main__":
    main()
