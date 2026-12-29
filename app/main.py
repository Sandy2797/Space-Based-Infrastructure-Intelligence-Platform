from fastapi import FastAPI

from app.api.asset_reviews import router as asset_reviews_router
from app.api.area_access import router as area_access_router
from app.api.auth import router as auth_router
from app.api.images import router as images_router
from app.api.monitoring_areas import router as monitoring_area_router
from app.api.detections import router as detection_router
from app.api.nbve import router as nbve_router
from app.api.cases import router as cases_router
from app.api.users import router as users_router
from app.api.infrastructure_assets import (
    router as infrastructure_assets_router,
)
from app.cors import configure_dashboard_cors


app = FastAPI(
    title="Space-Based Infrastructure Intelligence Platform",
    description="Backend API for satellite-based infrastructure monitoring",
    version="0.1.0",
)

configure_dashboard_cors(app)

app.include_router(auth_router)
app.include_router(area_access_router)
app.include_router(asset_reviews_router)
app.include_router(infrastructure_assets_router)
app.include_router(detection_router)
app.include_router(images_router)
app.include_router(monitoring_area_router)
app.include_router(nbve_router)
app.include_router(cases_router)
app.include_router(users_router)

@app.get("/")
def home():
    return {
        "project": "Space-Based Infrastructure Intelligence Platform",
        "status": "running",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "backend",
    }
