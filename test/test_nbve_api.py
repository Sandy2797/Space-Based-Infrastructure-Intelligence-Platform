
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

C1 = {
    "confidence": 0.92,
    "origin_category": "human_made",
    "quality_level": "good",
    "change_type": "construction",
    "area_m2": 1500,
    "asset_criticality": 5,
    "asset_distance_m": 80,
    "permit_status": "no_record",
    "forecast_risk": 0.6,
}


def sample_image(monitoring_area_id, acquired_at, file_reference):
    return {
        "monitoring_area_id": monitoring_area_id,
        "provider": "synthetic_test_data",
        "file_reference": file_reference,
        "acquired_at": acquired_at,
        "crs": "EPSG:4326",
        "width": 1024,
        "height": 1024,
        "band_count": 3,
    }


def create_detection(
    monitoring_area_id,
    confidence=0.9,
    origin="human_made",
    area_m2=None,
):
    before_response = client.post(
        "/api/v1/images",
        json=sample_image(
            monitoring_area_id,
            "2026-11-10T10:00:00Z",
            "a.tif",
        ),
    )
    assert before_response.status_code == 201, before_response.text
    before = before_response.json()

    after_response = client.post(
        "/api/v1/images",
        json=sample_image(
            monitoring_area_id,
            "2026-11-15T10:00:00Z",
            "b.tif",
        ),
    )
    assert after_response.status_code == 201, after_response.text
    after = after_response.json()

    response = client.post(
        "/api/v1/detections",
        json={
            "before_image_id": before["id"],
            "after_image_id": after["id"],
            "observed_at": "2026-11-20T08:30:00Z",
            "geometry": {
                "type": "Point",
                "coordinates": [31.05, 30.05],
            },
            "origin_category": origin,
            "confidence": confidence,
            "area_m2": area_m2,
            "model_version": "test-model",
        },
    )

    assert response.status_code == 201, response.text
    return response.json()["id"]


def test_evaluate_returns_ranked_actions():
    response = client.post("/api/v1/nbve/evaluate", json=C1)

    assert response.status_code == 200
    body = response.json()

    assert body["status"] == "ready_for_review"
    assert body["priority"]["band"] == "high"
    assert body["ranked_actions"][0]["action"] == "A2"
    assert body["ranked_actions"][0]["reason"]


def test_evaluate_with_missing_inputs_says_what_is_missing():
    response = client.post(
        "/api/v1/nbve/evaluate",
        json={"origin_category": "natural"},
    )

    assert response.status_code == 200
    body = response.json()

    assert body["status"] == "needs_more_information"
    assert body["missing"] == ["confidence"]


def test_evaluate_rejects_invalid_values():
    assert (
        client.post(
            "/api/v1/nbve/evaluate",
            json={"confidence": 1.5},
        ).status_code
        == 422
    )

    assert (
        client.post(
            "/api/v1/nbve/evaluate",
            json={"origin_category": "alien"},
        ).status_code
        == 422
    )


def test_detection_recommendation_uses_stored_fields_and_flags_the_rest(
    monitoring_area,
):
    detection_id = create_detection(
        monitoring_area_id=monitoring_area,
        confidence=0.9,
        origin="natural",
    )

    response = client.get(
        f"/api/v1/detections/{detection_id}/recommendation"
    )

    assert response.status_code == 200
    body = response.json()

    assert body["status"] == "ready_for_review"
    assert "Evidence quality unknown" in body["flags"]
    assert "No assets registered in monitoring area" in body["flags"]


def test_detection_recommendation_uses_stored_area(monitoring_area):
    detection_id = create_detection(
        monitoring_area_id=monitoring_area,
        confidence=0.9,
        origin="natural",
        area_m2=1200,
    )

    response = client.get(
        f"/api/v1/detections/{detection_id}/recommendation"
    )

    assert response.status_code == 200
    body = response.json()

    assert body["status"] == "ready_for_review"
    assert "Change size unknown" not in body["flags"]
    assert "Evidence quality unknown" in body["flags"]
    assert "No assets registered in monitoring area" in body["flags"]


def test_detection_recommendation_unknown_id_is_404():
    response = client.get(
        "/api/v1/detections/does-not-exist/recommendation"
    )

    assert response.status_code == 404
    assert response.json()["detail"] == "Detection not found"


def test_end_to_end_asset_detection_and_recommendation(
    monitoring_area,
):
    # 1. Create an infrastructure asset.
    asset_response = client.post(
        "/api/v1/infrastructure-assets",
        json={
            "monitoring_area_id": monitoring_area,
            "asset_name": "End-to-End Test Building",
            "asset_type": "building",
            "location": {
                "type": "Point",
                "coordinates": [31.05, 30.05],   
            },
            "criticality": 3, 
        },
    )

    assert asset_response.status_code == 201, asset_response.text
    asset_id = asset_response.json()["id"]

    # 2. Register images and create a detection.
    detection_id = create_detection(
        monitoring_area_id=monitoring_area,
        confidence=0.9,
        origin="human_made",
        area_m2=1200,
    )

    # 3. Retrieve the recommendation for the detection.
    recommendation_response = client.get(
        f"/api/v1/detections/{detection_id}/recommendation"
    )

    assert recommendation_response.status_code == 200
    recommendation = recommendation_response.json()

    assert recommendation["status"] == "ready_for_review"
    assert recommendation["ranked_actions"]
    assert "Evidence quality unknown" in recommendation["flags"]

    # 4. Retrieve detections near the infrastructure asset.
    nearby_response = client.get(
        f"/api/v1/detections/near-asset/{asset_id}",
        params={"radius_m": 500},
    )

    assert nearby_response.status_code == 200
    nearby_detections = nearby_response.json()

    assert any(
        detection["id"] == detection_id
        for detection in nearby_detections
    )


def test_recommendation_prefers_critical_asset_over_nearest(monitoring_area):
    for name, latitude, criticality in (
        ("Minor asset", 30.05, 1),
        ("Critical asset", 30.0502, 5),
    ):
        response = client.post(
            "/api/v1/infrastructure-assets",
            json={
                "monitoring_area_id": monitoring_area,
                "asset_name": name,
                "asset_type": "building",
                "location": {"type": "Point", "coordinates": [31.05, latitude]},
                "criticality": criticality,
            },
        )
        assert response.status_code == 201, response.text

    detection_id = create_detection(monitoring_area_id=monitoring_area)
    response = client.get(f"/api/v1/detections/{detection_id}/recommendation")

    assert response.status_code == 200
    assert response.json()["factors"]["I"] == 1.0
