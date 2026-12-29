"""Disposable hosted CI only. No published ports."""
import os
import httpx

with httpx.Client(base_url="http://api:8080", timeout=15) as api:
    assert api.get("/health").json()["status"] == "healthy"
    assert "text/html" in api.get("/access").headers["content-type"]
    assert api.get("/explore").status_code == 307
    assert api.get("/api/v1/cases").status_code == 401
    for endpoint in ("images", "monitoring-areas", "infrastructure-assets", "detections"):
        assert api.post("/api/v1/" + endpoint, json={}).status_code == 401
    print("Verified signed-out catalog writes require authentication.")
    result = api.post("/api/v1/auth/login", json={
        "email": os.environ["INITIAL_ADMIN_EMAIL"],
        "password": os.environ["INITIAL_ADMIN_PASSWORD"],
    })
    result.raise_for_status()
    api.headers["Authorization"] = "Bearer " + result.json()["access_token"]
    assert api.get("/api/v1/auth/me").json()["role"] == "admin"
    assert api.get("/api/v1/cases").json()["items"] == []
    assert api.get("/api/v1/asset-reviews/area-9").status_code == 503
    print("Hosted check passed for service, login, case queue and unconfigured private registry.")

    assert api.base_url.host == "api" and os.environ["INITIAL_ADMIN_EMAIL"] == "cloud-test@example.com"
    def create(path, body):
        response = api.post("/api/v1/" + path, json=body)
        response.raise_for_status()
        return response.json()["id"]

    area = create("monitoring-areas", {
        "name": "Disposable CI", "crs": "EPSG:4326",
        "geometry": {"type": "Polygon", "coordinates": [[[31,30],[31.1,30],[31.1,30.1],[31,30.1],[31,30]]]},
    })
    before, after = [create("images", {
        "monitoring_area_id": area, "provider": "synthetic_test_data",
        "file_reference": f"{day}.tif", "acquired_at": f"2026-11-{day}T10:00:00Z",
        "crs": "EPSG:4326", "width": 100, "height": 100, "band_count": 3,
    }) for day in (10, 15)]
    forecast = {"risk": 0.3, "window_days": 45, "uncertainty": 0.5, "model_version": "synthetic-v1"}
    detection = create("detections", {
        "before_image_id": before, "after_image_id": after, "observed_at": "2026-11-20T08:30:00Z",
        "geometry": {"type": "Point", "coordinates": [31.05, 30.05]},
        "origin_category": "human_made", "confidence": 0.92, "quality_level": "good",
        "change_type": "construction", "model_version": "synthetic-ci", "forecast": forecast,
    })
    case, = api.get("/api/v1/cases").json()["items"]
    assert case["detection_id"] == detection and case["forecast"] == forecast
    url = "/api/v1/cases/" + case["id"]
    body = {"decision": "dismiss", "notes": "Disposable example"}
    assert api.post(url + "/decision", json=body).status_code == 200
    assert api.post(url + "/decision", json=body).status_code == 409
    assert api.get(url).json()["status"] == "dismissed"
    print("PostGIS synthetic forecast, case, decision and replay checks passed.")

    history = api.get(url + "/history").json()["events"]
    decision, = [event for event in history if event["type"] == "decision_recorded"]
    assert decision["actor_id"] == api.get("/api/v1/auth/me").json()["id"]
    assert decision["details"]["decision"] == "dismiss"
    assert not any(event["type"] == "permit_check" for event in history)
    print("Verified one decision, correct actor and filtered case history.")
