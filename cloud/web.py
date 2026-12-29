import os
"""Serve React and authenticated APIs from the same HTTPS origin."""
from pathlib import Path
from fastapi import Depends, FastAPI, HTTPException, Response
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.api import area_access, asset_reviews, auth, cases, detections, images
from app.api import infrastructure_assets, monitoring_areas, nbve, users
from app.db.database import get_db
from security.dependencies import require_roles
from security.authorization.rbac import Role

EXPLORER = "https://space-infra-demo-sandy.plotnest645.chatgpt.site/#explore"


def application(web=Path("web")):
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    for module in (auth, cases, area_access, users, asset_reviews):
        app.include_router(module.router)
    # Raw catalog endpoints are administrators only until scoped GIS reads land.
    for module in (images, detections, infrastructure_assets, monitoring_areas, nbve):
        app.include_router(module.router, dependencies=[Depends(require_roles(Role.ADMIN))])

    @app.middleware("http")
    async def headers(request, call_next):
        if (os.getenv("VERCEL_ENV") == "production"
                and request.method not in {"GET", "HEAD", "OPTIONS"}
                and (request.method, request.url.path) not in {
                    ("POST", "/api/v1/auth/login"),
                    ("POST", "/api/v1/asset-reviews/area-9/decisions"),
                }):
            return Response(status_code=403, headers={"Cache-Control": "no-store"})
        response = await call_next(request)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; base-uri 'none'; frame-ancestors 'none'; "
            "object-src 'none'; form-action 'self'; style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob: https://*.tile.openstreetmap.org https://tile.openstreetmap.org")
        if not request.url.path.startswith("/assets/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/health")
    def health(db: Session = Depends(get_db)):
        if not db.scalar(text("SELECT postgis_lib_version() FROM alembic_version LIMIT 1")):
            raise HTTPException(503)
        return {"status": "healthy"}

    @app.get("/explore")
    def explore():
        return RedirectResponse(EXPLORER)

    if web is None:
        from cloud.imagery import router
        app.include_router(router)
        return app

    app.mount("/assets", StaticFiles(directory=web / "assets"), name="assets")

    @app.get("/{page:path}")
    def dashboard(page: str):
        if page.split("/")[0] not in {"", "cases", "map", "access", "history", "profile", "reset-password"}:
            return Response(status_code=404)
        return FileResponse(web / "index.html")
    return app
