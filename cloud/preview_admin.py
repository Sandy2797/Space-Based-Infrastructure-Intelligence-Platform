"""Preview-only initial account creation. Never expose an HTTP setup endpoint."""
import os

from sqlalchemy import text
from sqlalchemy.engine import make_url

from cloud.start import configure


def run():
    email = os.environ.pop("INITIAL_ADMIN_EMAIL", "").strip().lower()
    password = os.environ.pop("INITIAL_ADMIN_PASSWORD", "")
    if (os.getenv("VERCEL_ENV") != "preview"
            or os.getenv("VERCEL_GIT_COMMIT_REF") != "deploy/vercel-pilot-21k"):
        raise RuntimeError("Wrong preview")
    url = make_url(os.environ["CLOUD_DATABASE_URL"])
    if url.username != "pilot_web_21k" or url.query.get("sslmode") not in {"require", "verify-full"}:
        raise RuntimeError("Wrong connection")
    configure()
    os.environ["SECURITY_ENVIRONMENT"] = "production"
    from app.db.database import SessionLocal
    from app.models.user import UserDB
    from app.schemas.auth import LoginRequest
    from security.authentication.password import hash_password, verify_password
    from security.config import load_security_settings
    load_security_settings()
    with SessionLocal.begin() as db:
        if db.scalar(text("SELECT current_database()")) != "space_infra_pilot":
            raise RuntimeError("Wrong database")
        if db.scalar(text("SELECT version_num FROM alembic_version")) != "f031be97a2c4":
            raise RuntimeError("Unexpected migration revision")
        if not email and not password:
            print("Pilot configuration checked. Account creation skipped.")
            return
        request = LoginRequest(email=email, password=password)
        if len(password) < 16 or not password.strip():
            raise ValueError("Use a nonblank password of 16 to 1024 characters")
        db.execute(text("LOCK TABLE public.users IN SHARE ROW EXCLUSIVE MODE"))
        if db.scalar(text("SELECT EXISTS(SELECT 1 FROM public.users)")):
            print("Existing accounts preserved. No account changes.")
            return
        digest = hash_password(password)
        if not verify_password(password, digest):
            raise RuntimeError("Hash verification failed")
        db.add(UserDB(email=str(request.email), full_name="Platform administrator",
                      hashed_password=digest, role="admin", status="active"))
        db.flush()
    print("Initial pilot administrator created.")


if __name__ == "__main__":
    try:
        run()
    except Exception:
        raise SystemExit("Pilot setup failed. Check target, database access and private settings.") from None
