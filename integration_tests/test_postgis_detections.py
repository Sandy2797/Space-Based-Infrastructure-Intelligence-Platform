
from datetime import datetime, timedelta, timezone

from geoalchemy2.shape import from_shape
from shapely.geometry import Polygon, Point
from sqlalchemy.orm import Session

from app.models.monitoring_area import MonitoringAreaDB
from app.models.satellite_image import SatelliteImageDB
from app.models.infrastructure_asset import InfrastructureAssetDB
from app.models.detection import DetectionDB


def seed_detection_scenario(connection):
    area_polygon = Polygon([
        (31.0, 30.0),
        (31.1, 30.0),
        (31.1, 30.1),
        (31.0, 30.1),
        (31.0, 30.0),
    ])

    base_time = datetime(
        2026, 12, 1, 10, 0,
        tzinfo=timezone.utc,
    )

    with Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
    ) as db:
        area = MonitoringAreaDB(
            name="Nearby Detection Integration Area",
            crs="EPSG:4326",
            geometry=from_shape(area_polygon, srid=4326),
        )
        db.add(area)
        db.flush()

        before_image = SatelliteImageDB(
            monitoring_area_id=area.id,
            provider="Integration Test",
            file_reference="integration-before.tif",
            acquired_at=base_time,
            crs="EPSG:4326",
            width=100,
            height=100,
            band_count=3,
        )

        after_image = SatelliteImageDB(
            monitoring_area_id=area.id,
            provider="Integration Test",
            file_reference="integration-after.tif",
            acquired_at=base_time + timedelta(days=1),
            crs="EPSG:4326",
            width=100,
            height=100,
            band_count=3,
        )

        db.add_all([before_image, after_image])
        db.flush()

        asset = InfrastructureAssetDB(
            monitoring_area_id=area.id,
            asset_name="Nearby Test Asset",
            asset_type="substation",
            location=from_shape(
                Point(31.05, 30.05),
                srid=4326,
            ),
        )
        db.add(asset)
        db.flush()

        nearby_detection = DetectionDB(
            id="postgis-nearby-test",
            before_image_id=before_image.id,
            after_image_id=after_image.id,
            observed_at=base_time + timedelta(days=1),
            geometry=from_shape(
                Point(31.0505, 30.05),
                srid=4326,
            ),
            origin_category="human_made",
            confidence=0.95,
            model_version="integration-test",
        )

        distant_detection = DetectionDB(
            id="postgis-distant-test",
            before_image_id=before_image.id,
            after_image_id=after_image.id,
            observed_at=base_time + timedelta(days=1),
            geometry=from_shape(
                Point(31.08, 30.08),
                srid=4326,
            ),
            origin_category="human_made",
            confidence=0.90,
            model_version="integration-test",
        )

        db.add_all([
            nearby_detection,
            distant_detection,
        ])
        db.commit()

        return asset.id


def test_near_asset_uses_postgis_distance_in_meters(
    postgres_client,
    postgres_connection,
):
    asset_id = seed_detection_scenario(postgres_connection)

    response = postgres_client.get(
        f"/api/v1/detections/near-asset/{asset_id}",
        params={"radius_m": 100},
    )

    assert response.status_code == 200, response.text

    detections = response.json()
    detection_ids = {item["id"] for item in detections}

    assert "postgis-nearby-test" in detection_ids
    assert "postgis-distant-test" not in detection_ids


def test_near_asset_returns_empty_when_radius_is_too_small(
    postgres_client,
    postgres_connection,
):
    asset_id = seed_detection_scenario(postgres_connection)

    response = postgres_client.get(
        f"/api/v1/detections/near-asset/{asset_id}",
        params={"radius_m": 1},
    )

    assert response.status_code == 200, response.text
    assert response.json() == []