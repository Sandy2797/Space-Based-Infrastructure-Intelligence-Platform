"""Vercel API. No migrations, account setup or SQLite fallback on requests."""
import os

from fastapi import FastAPI
from fastapi.responses import JSONResponse


def build():
    if os.getenv("VERCEL_GIT_COMMIT_REF") == "test/week23d-integration" or not (os.getenv("CLOUD_DATABASE_URL") and os.getenv("SECURITY_JWT_SECRET")):
        offline = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

        @offline.middleware("http")
        async def unavailable(request, call_next):
            return JSONResponse({"detail": "Cloud setup pending"}, status_code=503,
                                headers={"Cache-Control": "no-store"})
        return offline

    from cloud.start import configure
    from sqlalchemy.engine import make_url
    url = make_url(os.environ["CLOUD_DATABASE_URL"])
    if url.query.get("sslmode") not in ("require", "verify-ca", "verify-full"):
        raise RuntimeError("TLS required")
    os.environ["SECURITY_ENVIRONMENT"] = "production"
    configure()
    from security.config import load_security_settings
    load_security_settings()
    from cloud.web import application
    return application(web=None)


app = build()
