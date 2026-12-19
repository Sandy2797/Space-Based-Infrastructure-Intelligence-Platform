import secrets
from datetime import datetime, timezone

from geoalchemy2.shape import from_shape
from shapely.geometry import Polygon
from sqlalchemy.orm import Session

from app.models.monitoring_area import MonitoringAreaDB
from app.models.satellite_image import SatelliteImageDB
from app.models.user import UserDB
from security.authentication.token import create_access_token


def test_detection_with_footprint_creates_case_on_postgis(
    postgres_client,
    postgres_connection,
    monkeypatch,
):
    secret = secrets.token_urlsafe(48)
    monkeypatch.setenv("SECURITY_JWT_SECRET", secret)
    area = Polygon([(31.0, 30.0), (31.1, 30.0), (31.1, 30.1), (31.0, 30.1)])

    with Session(
        bind=postgres_connection,
        join_transaction_mode="create_savepoint",
    ) as db:
        record = MonitoringAreaDB(
            name="PostGIS Case Area",
            crs="EPSG:4326",
            geometry=from_shape(area, srid=4326),
        )
        db.add(record)
        db.flush()
        images = [
            SatelliteImageDB(
                monitoring_area_id=record.id,
                provider="Integration Test",
                file_reference=f"case-{day}.tif",
                acquired_at=datetime(2026, 12, day, tzinfo=timezone.utc),
                crs="EPSG:4326",
                width=100,
                height=100,
                band_count=3,
            )
            for day in (1, 2)
        ]
        admin = UserDB(
            email=f"admin-{record.id}@example.com", hashed_password="unused",
            role="admin", status="active",
        )
        db.add(admin)
        db.add_all(images)
        db.commit()
        before_id, after_id = [image.id for image in images]
        admin_id = admin.id

    postgres_client.headers["Authorization"] = "Bearer " + create_access_token(
        admin_id, secret
    )

    response = postgres_client.post(
        "/api/v1/detections",
        json={
            "before_image_id": before_id,
            "after_image_id": after_id,
            "observed_at": "2026-12-02T00:00:00Z",
            "geometry": {"type": "Point", "coordinates": [31.05, 30.05]},
            "footprint": {
                "type": "Polygon",
                "coordinates": [[
                    [31.049, 30.049],
                    [31.051, 30.049],
                    [31.051, 30.051],
                    [31.049, 30.049],
                ]],
            },
            "origin_category": "human_made",
            "change_type": "construction",
            "confidence": 0.9,
            "model_version": "integration-test",
        },
    )
    assert response.status_code == 201, response.text
    detection_id = response.json()["id"]

    page = postgres_client.get("/api/v1/cases", params={"limit": 200}).json()
    case = next(
        c for c in page["items"] if c["detection_id"] == detection_id
    )
    url = f"/api/v1/cases/{case['id']}"
    recomputed = postgres_client.post(f"{url}/recompute")
    assert recomputed.status_code == 200, recomputed.text

    with Session(
        bind=postgres_connection,
        join_transaction_mode="create_savepoint",
    ) as db:
        reviewer = UserDB(
            email="postgis-reviewer@example.com",
            hashed_password="test-hash-not-a-real-password",
            role="reviewer",
            status="active",
        )
        db.add(reviewer)
        db.commit()
        reviewer_id = reviewer.id

    assigned = postgres_client.patch(
        f"{url}/assignment", json={"reviewer_id": reviewer_id}
    )
    assert assigned.status_code == 200, assigned.text
    assert assigned.json()["assignment_status"] == "assigned"
    listed = postgres_client.get(
        "/api/v1/users", params={"role": "reviewer"}
    ).json()
    assert reviewer_id in [user["id"] for user in listed]

    postgres_client.headers["Authorization"] = "Bearer " + create_access_token(
        reviewer_id, secret
    )
    decision = postgres_client.post(
        f"/api/v1/cases/{case['id']}/decision",
        json={"decision": "dismiss"},
    )
    assert decision.status_code == 200, decision.text
    assert decision.json()["status"] == "dismissed"

    events = postgres_client.get(f"{url}/history").json()["events"]
    assert [e["actor_id"] for e in events] == [None, admin_id, admin_id, reviewer_id]
    assert [e["type"] for e in events] == [
        "case_created",
        "recommendation_recomputed",
        "assignment_changed",
        "decision_recorded",
    ]
