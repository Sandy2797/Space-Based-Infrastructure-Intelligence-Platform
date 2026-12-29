import pytest
from fastapi.testclient import TestClient

from app.main import app

pytestmark = pytest.mark.usefixtures("case_admin")
client = TestClient(app)


def register_image(area_id, day):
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
    return response.json()["id"]


def create_detection(area_id, **overrides):
    body = {
        "before_image_id": register_image(area_id, "10"),
        "after_image_id": register_image(area_id, "15"),
        "observed_at": "2026-11-20T08:30:00Z",
        "geometry": {"type": "Point", "coordinates": [31.05, 30.05]},
        "origin_category": "human_made",
        "confidence": 0.92,
        "quality_level": "good",
        "change_type": "construction",
        "model_version": "test-model",
        **overrides,
    }
    response = client.post("/api/v1/detections", json=body)
    assert response.status_code == 201, response.text
    return response.json()["id"]


def only_case():
    page = client.get("/api/v1/cases").json()
    assert page["total"] == 1
    return page["items"][0]


def decide(case_id, **body):
    return client.post(f"/api/v1/cases/{case_id}/decision", json=body)


def test_new_detection_creates_one_stored_case(monitoring_area):
    detection_id = create_detection(monitoring_area)
    case = only_case()

    assert case["detection_id"] == detection_id
    assert case["status"] == "ready_for_review"
    assert case["point"] == [31.05, 30.05]
    assert case["permit"] == {
        "status": "insufficient_data",
        "record_ref": None,
        "checked_at": None,
    }
    assert case["nearest_asset"] is None
    assert client.get(f"/api/v1/cases/{case['id']}").json() == case


def test_unknown_criticality_is_visible_to_nbve(monitoring_area):
    result = client.post(
        "/api/v1/infrastructure-assets",
        json={
            "monitoring_area_id": monitoring_area,
            "asset_name": "Campus",
            "asset_type": "university",
            "location": {"type": "Point", "coordinates": [31.05, 30.0502]},
        },
    )
    assert result.status_code == 201
    create_detection(monitoring_area)
    case = only_case()
    assert case["nearest_asset"]["criticality"] is None
    assert "Asset criticality unknown" in case["recommendation"]["flags"]


def test_case_stores_nearby_asset(monitoring_area):
    client.post(
        "/api/v1/infrastructure-assets",
        json={
            "monitoring_area_id": monitoring_area,
            "asset_name": "Substation",
            "asset_type": "substation",
            "criticality": 5,
            "location": {"type": "Point", "coordinates": [31.05, 30.0502]},
        },
    )
    create_detection(monitoring_area)
    asset = only_case()["nearest_asset"]

    assert asset["name"] == "Substation"
    assert asset["criticality"] == 5
    assert 15 < asset["distance_m"] < 30


def test_missing_confidence_needs_information_and_cannot_be_decided(
    monitoring_area,
):
    create_detection(monitoring_area, confidence=None)
    case = only_case()

    assert case["status"] == "needs_more_information"
    assert case["recommendation"]["missing"] == ["confidence"]
    assert decide(case["id"], decision="dismiss").status_code == 409


def test_list_sorts_by_priority_and_filters(monitoring_area):
    unranked = create_detection(monitoring_area, confidence=None)
    low = create_detection(
        monitoring_area, origin_category="natural", change_type=None
    )
    high = create_detection(monitoring_area)

    items = client.get("/api/v1/cases").json()["items"]
    assert [c["detection_id"] for c in items] == [high, low, unranked]

    page = client.get(
        "/api/v1/cases", params={"origin_category": "natural"}
    ).json()
    assert [c["detection_id"] for c in page["items"]] == [low]

    band = items[0]["recommendation"]["priority"]["band"]
    banded = client.get("/api/v1/cases", params={"band": band}).json()
    assert high in [c["detection_id"] for c in banded["items"]]

    paged = client.get("/api/v1/cases", params={"limit": 1, "offset": 1})
    assert paged.json()["total"] == 3
    assert paged.json()["items"][0]["detection_id"] == low

    assert client.get("/api/v1/cases", params={"q": "%"}).json()["total"] == 0


def test_decision_updates_status(monitoring_area):
    create_detection(monitoring_area)
    case = only_case()
    action = case["recommendation"]["ranked_actions"][0]["action"]

    response = decide(
        case["id"],
        decision="choose_action",
        chosen_action=action,
        notes="Asked the district office",
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "awaiting_verification"

    response = decide(case["id"], decision="confirm_change")
    assert response.json()["status"] == "confirmed_change"
    assert decide(case["id"], decision="dismiss").status_code == 409


def test_decision_rejects_action_that_was_not_offered(monitoring_area):
    create_detection(monitoring_area)
    case = only_case()

    offered = {a["action"] for a in case["recommendation"]["ranked_actions"]}
    missing = sorted({"A1", "A2", "A3", "A4", "A5"} - offered)[0]

    assert decide(
        case["id"], decision="choose_action", chosen_action=missing
    ).status_code == 422
    assert decide(case["id"], decision="choose_action").status_code == 422
    assert only_case()["status"] == "ready_for_review"


def test_unknown_ids_return_404():
    assert client.get("/api/v1/cases/nope").status_code == 404
    assert decide("nope", decision="dismiss").status_code == 404
    assert client.get("/api/v1/detections/nope").status_code == 404


def test_detection_footprint_and_forecast_are_stored(monitoring_area):
    footprint = {
        "type": "Polygon",
        "coordinates": [[
            [31.049, 30.049],
            [31.051, 30.049],
            [31.051, 30.051],
            [31.049, 30.051],
            [31.049, 30.049],
        ]],
    }
    forecast = {"risk": 0.6, "window_days": 30, "uncertainty": 0.3}
    detection_id = create_detection(
        monitoring_area, footprint=footprint, forecast=forecast
    )
    body = client.get(f"/api/v1/detections/{detection_id}").json()

    assert body["footprint"] == footprint
    assert body["forecast"] == forecast
    flags = only_case()["recommendation"]["flags"]
    assert "No forecast context" not in flags


def history(case_id):
    response = client.get(f"/api/v1/cases/{case_id}/history")
    assert response.status_code == 200, response.text
    return response.json()["events"]


def test_recompute_uses_new_asset_and_keeps_old_ranking(monitoring_area):
    create_detection(monitoring_area)
    before = only_case()
    client.post(
        "/api/v1/infrastructure-assets",
        json={
            "monitoring_area_id": monitoring_area,
            "asset_name": "Substation",
            "asset_type": "substation",
            "criticality": 5,
            "location": {"type": "Point", "coordinates": [31.05, 30.0502]},
        },
    )

    response = client.post(f"/api/v1/cases/{before['id']}/recompute")
    assert response.status_code == 200, response.text
    after = response.json()
    assert after["nearest_asset"]["name"] == "Substation"
    assert after["recommendation"]["factors"]["I"] == 1.0

    events = history(before["id"])
    assert [e["type"] for e in events] == [
        "case_created",
        "recommendation_recomputed",
    ]
    details = events[1]["details"]
    assert details["previous_recommendation"] == before["recommendation"]
    assert details["recommendation"] == after["recommendation"]


def test_recompute_keeps_review_progress_and_history_order(monitoring_area):
    create_detection(monitoring_area)
    case = only_case()
    action = case["recommendation"]["ranked_actions"][0]["action"]
    decide(case["id"], decision="choose_action", chosen_action=action)

    response = client.post(f"/api/v1/cases/{case['id']}/recompute")
    assert response.json()["status"] == "awaiting_verification"
    decide(case["id"], decision="dismiss", notes="Not a change")

    events = history(case["id"])
    assert [e["type"] for e in events] == [
        "case_created",
        "decision_recorded",
        "recommendation_recomputed",
        "decision_recorded",
    ]
    assert events[0]["to_status"] == "ready_for_review"
    assert events[-1]["details"]["notes"] == "Not a change"


def test_recompute_is_refused_for_final_and_unknown_cases(monitoring_area):
    create_detection(monitoring_area)
    case = only_case()
    decide(case["id"], decision="dismiss")

    url = f"/api/v1/cases/{case['id']}/recompute"
    assert client.post(url).status_code == 409
    assert len(history(case["id"])) == 2
    assert client.post("/api/v1/cases/nope/recompute").status_code == 404
    assert client.get("/api/v1/cases/nope/history").status_code == 404


@pytest.mark.parametrize("latitude,selected,impact", [(30.058, "Unrated", 0.2), (30.0502, "Rated", 1.0)])
def test_unrated_context_stored_and_preview(monitoring_area, latitude, selected, impact):
    for name, y, rating in [("Unrated", 30.05, None), ("Rated", latitude, 5)]:
        response = client.post("/api/v1/infrastructure-assets", json={
            "monitoring_area_id": monitoring_area, "asset_type": "school",
            "asset_name": name, "criticality": rating,
            "location": {"type":"Point", "coordinates":[31.05,y]},
        })
        assert response.status_code == 201
    detection = create_detection(monitoring_area)
    case = only_case()
    assert case["nearest_asset"]["name"] == selected
    if selected == "Unrated":
        assert case["nearest_asset"]["criticality"] is None
    preview = client.get(f"/api/v1/detections/{detection}/recommendation").json()
    for rec in (case["recommendation"], preview):
        assert rec["unrated_asset_in_range"] is True
        assert rec["factors"]["I"] == impact
        assert all(a["effort_level"] and a["effort"] is not None for a in rec["ranked_actions"])
        assert not any(a["action"] == "A5" for a in rec["ranked_actions"])
