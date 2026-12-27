
import pytest
from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def sample_area():
    return {
        "name": "Test Monitoring Area",
        "crs": "EPSG:4326",
        "geometry": {
            "type": "Polygon",
            "coordinates": [[
                [31.0, 30.0],
                [31.1, 30.0],
                [31.1, 30.1],
                [31.0, 30.1],
                [31.0, 30.0],
            ]],
        },
    }


def create_monitoring_area():
    response = client.post(
        "/api/v1/monitoring-areas",
        json=sample_area(),
    )

    assert response.status_code == 201

    return response.json()["id"]


def sample_asset(monitoring_area_id, location=None):
    if location is None:
        location = {
            "type": "Point",
            "coordinates": [31.05, 30.05],
        }

    return {
    "monitoring_area_id": monitoring_area_id,
    "asset_name": "Test Building",
    "asset_type": "building",
    "criticality": 3,
    "location": location,
}


def test_create_infrastructure_asset():
    area_id = create_monitoring_area()

    response = client.post(
        "/api/v1/infrastructure-assets",
        json=sample_asset(area_id),
    )

    assert response.status_code == 201
    assert response.json()["id"] == 1
    assert response.json()["asset_name"] == "Test Building"
    assert response.json()["monitoring_area_id"] == area_id


def test_list_infrastructure_assets():
    area_id = create_monitoring_area()

    client.post(
        "/api/v1/infrastructure-assets",
        json=sample_asset(area_id),
    )

    response = client.get(
        "/api/v1/infrastructure-assets"
    )

    assert response.status_code == 200
    assert len(response.json()) == 1


def test_get_infrastructure_asset():
    area_id = create_monitoring_area()

    create_response = client.post(
        "/api/v1/infrastructure-assets",
        json=sample_asset(area_id),
    )

    asset_id = create_response.json()["id"]

    response = client.get(
        f"/api/v1/infrastructure-assets/{asset_id}"
    )

    assert response.status_code == 200
    assert response.json()["asset_name"] == "Test Building"


def test_get_missing_infrastructure_asset():
    response = client.get(
        "/api/v1/infrastructure-assets/999"
    )

    assert response.status_code == 404


def test_reject_missing_monitoring_area():
    response = client.post(
        "/api/v1/infrastructure-assets",
        json=sample_asset(999),
    )

    assert response.status_code == 404


def test_reject_asset_outside_monitoring_area():
    area_id = create_monitoring_area()

    location = {
        "type": "Point",
        "coordinates": [31.2, 30.2],
    }

    response = client.post(
        "/api/v1/infrastructure-assets",
        json=sample_asset(area_id, location),
    )

    assert response.status_code == 422


def test_reject_invalid_coordinate_ranges():
    area_id = create_monitoring_area()

    location = {
        "type": "Point",
        "coordinates": [181, 30],
    }

    response = client.post(
        "/api/v1/infrastructure-assets",
        json=sample_asset(area_id, location),
    )

    assert response.status_code == 422


def test_reject_unsupported_geometry():
    area_id = create_monitoring_area()

    location = {
        "type": "GeometryCollection",
        "geometries": [],
    }

    response = client.post(
        "/api/v1/infrastructure-assets",
        json=sample_asset(area_id, location),
    )

    assert response.status_code == 422


def test_reject_invalid_polygon():
    area_id = create_monitoring_area()

    location = {
        "type": "Polygon",
        "coordinates": [[
            [31.02, 30.02],
            [31.08, 30.08],
            [31.08, 30.02],
            [31.02, 30.08],
            [31.02, 30.02],
        ]],
    }

    response = client.post(
        "/api/v1/infrastructure-assets",
        json=sample_asset(area_id, location),
    )

    assert response.status_code == 422


def test_reject_empty_asset_name():
    area_id = create_monitoring_area()

    data = sample_asset(area_id)
    data["asset_name"] = "   "

    response = client.post(
        "/api/v1/infrastructure-assets",
        json=data,
    )

    assert response.status_code == 422


def test_create_road_using_linestring():
    area_id = create_monitoring_area()

    location = {
        "type": "LineString",
        "coordinates": [
            [31.02, 30.02],
            [31.05, 30.05],
            [31.08, 30.08],
        ],
    }

    data = sample_asset(area_id, location)
    data["asset_name"] = "Test Road"
    data["asset_type"] = "road"

    response = client.post(
        "/api/v1/infrastructure-assets",
        json=data,
    )

    assert response.status_code == 201
    assert response.json()["asset_type"] == "road"

def test_filter_assets_by_monitoring_area():
    first_area = create_monitoring_area()
    second_area = create_monitoring_area()

    client.post(
        "/api/v1/infrastructure-assets",
        json=sample_asset(first_area),
    )

    client.post(
        "/api/v1/infrastructure-assets",
        json=sample_asset(second_area),
    )

    response = client.get(
        f"/api/v1/infrastructure-assets?monitoring_area_id={first_area}"
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["monitoring_area_id"] == first_area


def test_filter_assets_by_type():
    area_id = create_monitoring_area()

    client.post(
        "/api/v1/infrastructure-assets",
        json=sample_asset(area_id),
    )

    road = sample_asset(area_id)
    road["asset_name"] = "Test Road"
    road["asset_type"] = "road"

    client.post(
        "/api/v1/infrastructure-assets",
        json=road,
    )

    response = client.get(
        "/api/v1/infrastructure-assets?asset_type=ROAD"
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["asset_type"] == "road"


def test_filter_assets_by_bounding_box():
    area_id = create_monitoring_area()

    client.post(
        "/api/v1/infrastructure-assets",
        json=sample_asset(area_id),
    )

    second_location = {
        "type": "Point",
        "coordinates": [31.08, 30.08],
    }

    client.post(
        "/api/v1/infrastructure-assets",
        json=sample_asset(area_id, second_location),
    )

    response = client.get(
        "/api/v1/infrastructure-assets",
        params={
            "bbox": "31.04,30.04,31.06,30.06"
        },
    )

    assert response.status_code == 200
    assert len(response.json()) == 1
    assert response.json()[0]["asset_name"] == "Test Building"


def test_reject_malformed_bounding_box():
    response = client.get(
        "/api/v1/infrastructure-assets?bbox=31,30,31.1"
    )

    assert response.status_code == 422


def test_reject_invalid_bounding_box_coordinates():
    response = client.get(
        "/api/v1/infrastructure-assets",
        params={
            "bbox": "31.1,30,31.0,30.1"
        },
    )

    assert response.status_code == 422


def test_create_infrastructure_asset_transforms_epsg3857():
    area_id = create_monitoring_area()

    location = {
        "type": "Point",
        "coordinates": [
            3456470.1891311444,
            3509978.497738587,
        ],
    }

    data = sample_asset(area_id, location)
    data["crs"] = "EPSG:3857"

    response = client.post(
        "/api/v1/infrastructure-assets",
        json=data,
    )

    assert response.status_code == 201, response.text

    result = response.json()

    assert result["location_crs"] == "EPSG:4326"

    longitude, latitude = result["location"]["coordinates"]

    assert abs(longitude - 31.05) < 0.00001
    assert abs(latitude - 30.05) < 0.00001

def test_create_asset_returns_criticality():
    area_id = create_monitoring_area()

    data = sample_asset(area_id)
    data["criticality"] = 5

    response = client.post(
        "/api/v1/infrastructure-assets",
        json=data,
    )

    assert response.status_code == 201
    assert response.json()["criticality"] == 5


@pytest.mark.parametrize("omit", [True, False])
def test_unknown_criticality_round_trip(omit):
    data = sample_asset(create_monitoring_area())
    data["criticality"] = None
    if omit:
        del data["criticality"]
    response = client.post("/api/v1/infrastructure-assets", json=data)
    assert response.status_code == 201
    assert response.json()["criticality"] is None
    saved = client.get(f"/api/v1/infrastructure-assets/{response.json()['id']}")
    assert saved.json()["criticality"] is None


def test_duplicate_preserves_original_and_accepts_distinct_sites():
    url = "/api/v1/infrastructure-assets"
    data = sample_asset(create_monitoring_area())
    data.update(asset_name="École  Alpha", criticality=None)
    original = client.post(url, json=data)
    assert original.status_code == 201
    repeat = dict(data, asset_name="  E\u0301COLE alpha ", asset_type=" BUILDING ", criticality=5)
    assert client.post(url, json=repeat).status_code == 409
    assert client.get(url).json() == [original.json()]
    for change in [
        {"location": {"type": "Point", "coordinates": [31.051, 30.05]}},
        {"asset_type": "library"},
        {"asset_name": "Another school"},
        {"monitoring_area_id": create_monitoring_area()},
    ]:
        assert client.post(url, json={**data, **change}).status_code == 201


def test_same_polygon_with_reversed_ring_conflicts():
    url = "/api/v1/infrastructure-assets"
    ring = [[31.02, 30.02], [31.07, 30.02], [31.03, 30.07], [31.02, 30.02]]
    data = sample_asset(create_monitoring_area(), {"type": "Polygon", "coordinates": [ring]})
    assert client.post(url, json=data).status_code == 201
    ring.reverse()
    assert client.post(url, json=data).status_code == 409


@pytest.mark.parametrize("coords", [[31.05, 30.05, 2], [31.0], [], [None, 30]])
def test_asset_invalid_point(coords):
    data = sample_asset(create_monitoring_area(), {"type": "Point", "coordinates": coords})
    assert client.post("/api/v1/infrastructure-assets", json=data).status_code == 422


def test_reject_asset_with_invalid_criticality():
    area_id = create_monitoring_area()

    for invalid_value in (0, 6, True, False, 2.5, "3", 3.0):
        data = sample_asset(area_id)
        data["criticality"] = invalid_value

        response = client.post(
            "/api/v1/infrastructure-assets",
            json=data,
        )

        assert response.status_code == 422


def test_asset_response_includes_criticality():
    area_id = create_monitoring_area()

    create_response = client.post(
        "/api/v1/infrastructure-assets",
        json=sample_asset(area_id),
    )

    asset_id = create_response.json()["id"]

    response = client.get(
        f"/api/v1/infrastructure-assets/{asset_id}"
    )

    assert response.status_code == 200
    assert response.json()["criticality"] == 3    