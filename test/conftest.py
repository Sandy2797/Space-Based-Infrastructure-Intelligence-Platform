import os
import secrets

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.models.case import CaseDB
from app.models.user import UserDB
from app.models.monitoring_area import MonitoringAreaDB
from security.authentication.token import create_access_token
from app.db.database import (
    Base,
    get_db,
    enable_sqlite_foreign_keys,
)

# Register all database models.
import app.models.detection
import app.models.infrastructure_asset
import app.models.satellite_image

from app.main import app


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch, request):
    """Create a separate database for each test."""

    db_path = tmp_path / "test_api.sqlite3"

    test_engine = create_engine(
        f"sqlite:///{db_path.as_posix()}"
    )

    # Enable SQLite foreign-key enforcement.
    enable_sqlite_foreign_keys(test_engine)

    # Create all database tables.
    Base.metadata.create_all(bind=test_engine)

    def override_get_db():
        with Session(test_engine) as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db
    # Background reset tasks must use the same isolated database as API tests.
    monkeypatch.setattr(
        "security.authentication.password_reset_tasks.SessionLocal",
        lambda: Session(test_engine),
    )

    # Existing GIS behavior tests run as an authenticated administrator.
    # Authentication-negative and role-scope tests use explicit credentials.
    authenticated_modules = {
        "test_images",
        "test_image_registration",
        "test_monitoring_areas",
        "test_infrastructure_assets",
        "test_detections",
        "test_detection_contract",
        "test_nbve_api",
    }
    if request.module.__name__.rsplit(".", 1)[-1] in authenticated_modules:
        secret = secrets.token_urlsafe(48)
        monkeypatch.setenv("SECURITY_JWT_SECRET", secret)
        with Session(test_engine) as db:
            admin = UserDB(
                email=f"test-admin-{secrets.token_hex(8)}@example.com",
                role="admin",
                status="active",
                hashed_password="unused",
            )
            db.add(admin)
            db.commit()
            token = create_access_token(
                admin.id, secret, token_version=admin.token_version
            )
        module_client = getattr(request.module, "client", None)
        if module_client is not None:
            module_client.headers["Authorization"] = f"Bearer {token}"

    yield test_engine

    app.dependency_overrides.pop(get_db, None)

    test_engine.dispose()

def sample_monitoring_area_geometry():
    return {
        "type": "Polygon",
        "coordinates": [[
            [31.0, 30.0],
            [31.1, 30.0],
            [31.1, 30.1],
            [31.0, 30.1],
            [31.0, 30.0],
        ]],
    }


@pytest.fixture
def monitoring_area(isolated_database):
    with Session(isolated_database) as db:
        area = MonitoringAreaDB(
            name="Test Monitoring Area",
            crs="EPSG:4326",
            geometry=sample_monitoring_area_geometry(),
        )

        db.add(area)
        db.commit()
        db.refresh(area)

        return area.id


@pytest.fixture
def two_monitoring_areas(isolated_database, monitoring_area):
    with Session(isolated_database) as db:
        second_area = MonitoringAreaDB(
            name="Second Test Monitoring Area",
            crs="EPSG:4326",
            geometry=sample_monitoring_area_geometry(),
        )

        db.add(second_area)
        db.commit()
        db.refresh(second_area)

        return monitoring_area, second_area.id


@pytest.fixture
def case_admin(isolated_database, monkeypatch, request):
    """Authenticate the module client for existing case workflow tests."""
    secret = secrets.token_urlsafe(48)
    monkeypatch.setenv("SECURITY_JWT_SECRET", secret)
    with Session(isolated_database) as db:
        admin = UserDB(
            email="admin@example.com", role="admin", status="active",
            hashed_password="unused",
        )
        db.add(admin)
        db.commit()
        token = create_access_token(admin.id, secret)
    monkeypatch.setitem(request.module.client.headers, "Authorization", f"Bearer {token}")


@pytest.fixture
def case_id(monitoring_area, isolated_database, monkeypatch):
    secret = os.getenv("SECURITY_JWT_SECRET") or secrets.token_urlsafe(48)
    monkeypatch.setenv("SECURITY_JWT_SECRET", secret)
    with Session(isolated_database) as db:
        admin = UserDB(
            email=f"case-seed-admin-{secrets.token_hex(8)}@example.com",
            role="admin",
            status="active",
            hashed_password="unused",
        )
        db.add(admin)
        db.commit()
        token = create_access_token(admin.id, secret, token_version=admin.token_version)
    client = TestClient(app)
    client.headers["Authorization"] = f"Bearer {token}"
    images = []
    for day in ("10", "15"):
        response = client.post(
            "/api/v1/images",
            json={
                "monitoring_area_id": monitoring_area,
                "provider": "synthetic_test_data",
                "file_reference": f"{day}.tif",
                "acquired_at": f"2026-11-{day}T10:00:00Z",
                "crs": "EPSG:4326",
                "width": 100,
                "height": 100,
                "band_count": 3,
            },
        )
        assert response.status_code == 201, response.text
        images.append(response.json()["id"])
    response = client.post(
        "/api/v1/detections",
        json={
            "before_image_id": images[0],
            "after_image_id": images[1],
            "observed_at": "2026-11-20T08:30:00Z",
            "geometry": {"type": "Point", "coordinates": [31.05, 30.05]},
            "origin_category": "human_made",
            "confidence": 0.9,
            "quality_level": "good",
            "change_type": "construction",
            "model_version": "test-model",
        },
    )
    assert response.status_code == 201, response.text
    with Session(isolated_database) as db:
        return db.scalars(select(CaseDB.id)).one()
