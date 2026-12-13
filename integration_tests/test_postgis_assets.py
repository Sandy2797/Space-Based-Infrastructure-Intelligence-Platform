
from geoalchemy2.shape import from_shape
from shapely.geometry import Polygon, Point
from sqlalchemy.orm import Session

from app.models.monitoring_area import MonitoringAreaDB
from app.models.infrastructure_asset import InfrastructureAssetDB


def create_monitoring_area(connection):
    polygon = Polygon([
        (31.0, 30.0),
        (31.1, 30.0),
        (31.1, 30.1),
        (31.0, 30.1),
        (31.0, 30.0),
    ])

    with Session(
        bind=connection,
        join_transaction_mode="create_savepoint",
    ) as db:
        area = MonitoringAreaDB(
            name="PostGIS Integration Area",
            crs="EPSG:4326",
            geometry=from_shape(polygon, srid=4326),
        )
        db.add(area)
        db.commit()
        db.refresh(area)
        return area.id


def test_asset_creation_and_postgis_bbox_filter(
    postgres_client,
    postgres_connection,
):
    area_id = create_monitoring_area(postgres_connection)

    # Create an asset through the real FastAPI endpoint.
    response = postgres_client.post(
        "/api/v1/infrastructure-assets",
        json={
            "monitoring_area_id": area_id,
            "asset_name": "PostGIS Test Substation",
            "asset_type": "substation", "criticality": 3,
            "crs": "EPSG:4326",
            "location": {
                "type": "Point",
                "coordinates": [31.05, 30.05],
            },
        },
    )

    assert response.status_code == 201, response.text

    created = response.json()
    assert created["monitoring_area_id"] == area_id
    assert created["location_crs"] == "EPSG:4326"
    assert created["location"]["type"] == "Point"
    assert created["location"]["coordinates"] == [31.05, 30.05]

    # This query must use the PostgreSQL ST_Intersects branch.
    response = postgres_client.get(
        "/api/v1/infrastructure-assets",
        params={
            "monitoring_area_id": area_id,
            "bbox": "31.04,30.04,31.06,30.06",
        },
    )

    assert response.status_code == 200, response.text
    assets = response.json()

    assert len(assets) == 1
    assert assets[0]["id"] == created["id"]


def test_postgis_bbox_excludes_asset_outside_box(
    postgres_client,
    postgres_connection,
):
    area_id = create_monitoring_area(postgres_connection)

    with Session(
        bind=postgres_connection,
        join_transaction_mode="create_savepoint",
    ) as db:
        asset = InfrastructureAssetDB(
            monitoring_area_id=area_id,
            asset_name="Outside Bounding Box",
            asset_type="road",
            location=from_shape(
                Point(31.08, 30.08),
                srid=4326,
            ),
        )
        db.add(asset)
        db.commit()

    response = postgres_client.get(
        "/api/v1/infrastructure-assets",
        params={
            "monitoring_area_id": area_id,
            "bbox": "31.04,30.04,31.06,30.06",
        },
    )

    assert response.status_code == 200, response.text
    assert response.json() == []