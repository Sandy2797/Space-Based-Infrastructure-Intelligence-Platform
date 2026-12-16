from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def detection_body(area_id, **extra):
    ids = []
    for day in ("10", "15"):
        response = client.post(
            "/api/v1/images",
            json={
                "monitoring_area_id": area_id,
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
        ids.append(response.json()["id"])

    return {
        "before_image_id": ids[0],
        "after_image_id": ids[1],
        "observed_at": "2026-11-20T08:30:00Z",
        "geometry": {"type": "Point", "coordinates": [31.05, 30.05]},
        "origin_category": "uncertain",
        "model_version": "test-model",
        **extra,
    }


def test_quality_and_change_type_defaults(monitoring_area):
    response = client.post(
        "/api/v1/detections", json=detection_body(monitoring_area)
    )

    assert response.status_code == 201, response.text
    assert response.json()["crs"] == "EPSG:4326"
    assert response.json()["quality_level"] == "unknown"
    assert response.json()["change_type"] is None


def test_other_crs_is_rejected(monitoring_area):
    response = client.post(
        "/api/v1/detections",
        json=detection_body(monitoring_area, crs="EPSG:32636"),
    )

    assert response.status_code == 422
