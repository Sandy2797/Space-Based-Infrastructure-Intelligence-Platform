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


def sample_image(acquired_at, file_reference):
    return {
        "monitoring_area_id": 1,
        "provider": "synthetic_test_data",
        "file_reference": file_reference,
        "acquired_at": acquired_at,
        "crs": "EPSG:4326",
        "width": 1024,
        "height": 1024,
        "band_count": 3,
    }


def create_detection(confidence=0.9, origin="human_made"):
    before = client.post("/api/v1/images", json=sample_image("2026-11-01T10:00:00Z", "a.tif")).json()
    after = client.post("/api/v1/images", json=sample_image("2026-11-15T10:00:00Z", "b.tif")).json()
    response = client.post(
        "/api/v1/detections",
        json={
            "before_image_id": before["id"],
            "after_image_id": after["id"],
            "observed_at": "2026-11-20T08:30:00Z",
            "geometry": {"type": "Point", "coordinates": [31.3, 30.08]},
            "origin_category": origin,
            "confidence": confidence,
            "model_version": "test-model",
        },
    )
    assert response.status_code == 201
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
    response = client.post("/api/v1/nbve/evaluate", json={"origin_category": "natural"})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "needs_more_information"
    assert body["missing"] == ["confidence"]


def test_evaluate_rejects_invalid_values():
    assert client.post("/api/v1/nbve/evaluate", json={"confidence": 1.5}).status_code == 422
    assert client.post("/api/v1/nbve/evaluate", json={"origin_category": "alien"}).status_code == 422


def test_detection_recommendation_uses_stored_fields_and_flags_the_rest():
    detection_id = create_detection(confidence=0.9, origin="natural")
    response = client.get(f"/api/v1/detections/{detection_id}/recommendation")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ready_for_review"
    assert "Evidence quality unknown" in body["flags"]
    assert "No asset data" in body["flags"]


def test_detection_recommendation_unknown_id_is_404():
    response = client.get("/api/v1/detections/does-not-exist/recommendation")
    assert response.status_code == 404
    assert response.json()["detail"] == "Detection not found"
