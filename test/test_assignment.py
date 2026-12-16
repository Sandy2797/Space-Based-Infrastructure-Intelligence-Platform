import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.main import app
from app.models.user import UserDB

client = TestClient(app)


@pytest.fixture
def make_user(isolated_database):
    def make(email, role="reviewer", status="active", name=None):
        with Session(isolated_database) as db:
            user = UserDB(
                email=email,
                hashed_password="test-hash-not-a-real-password",
                role=role,
                status=status,
                full_name=name,
            )
            db.add(user)
            db.commit()
            return user.id

    return make


@pytest.fixture
def case_id(monitoring_area):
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
    return client.get("/api/v1/cases").json()["items"][0]["id"]


def assign(case_id, reviewer_id):
    return client.patch(
        f"/api/v1/cases/{case_id}/assignment",
        json={"reviewer_id": reviewer_id},
    )


def test_new_case_is_unassigned(case_id):
    case = client.get(f"/api/v1/cases/{case_id}").json()
    assert case["assigned_reviewer"] is None
    assert case["assignment_status"] == "unassigned"


def test_assign_reassign_and_remove(case_id, make_user):
    first = make_user("a@example.com", name="Amal")
    second = make_user("b@example.com", name="Basma")

    case = assign(case_id, first).json()
    assert case["assigned_reviewer"] == {"id": first, "name": "Amal"}
    assert case["assignment_status"] == "assigned"

    assert assign(case_id, second).json()["assigned_reviewer_id"] == second
    removed = assign(case_id, None).json()
    assert removed["assigned_reviewer"] is None
    assert removed["assignment_status"] == "unassigned"

    events = client.get(f"/api/v1/cases/{case_id}/history").json()["events"]
    changes = [e["details"] for e in events if e["type"] == "assignment_changed"]
    assert changes == [
        {"previous_reviewer_id": None, "new_reviewer_id": first},
        {"previous_reviewer_id": first, "new_reviewer_id": second},
        {"previous_reviewer_id": second, "new_reviewer_id": None},
    ]


def test_assigning_the_same_reviewer_adds_no_history(case_id, make_user):
    reviewer = make_user("a@example.com")
    assign(case_id, reviewer)
    assign(case_id, reviewer)

    events = client.get(f"/api/v1/cases/{case_id}/history").json()["events"]
    assert [e["type"] for e in events].count("assignment_changed") == 1


@pytest.mark.parametrize(
    "role, status",
    [
        ("analyst", "active"),
        ("admin", "active"),
        ("reviewer", "inactive"),
        ("reviewer", "suspended"),
    ],
)
def test_ineligible_users_cannot_be_assigned(
    case_id, make_user, role, status
):
    user = make_user("x@example.com", role=role, status=status)

    assert assign(case_id, user).status_code == 422
    assert assign(case_id, "no-such-user").status_code == 422
    case = client.get(f"/api/v1/cases/{case_id}").json()
    assert case["assignment_status"] == "unassigned"


def test_unknown_case_returns_404(make_user):
    assert assign("nope", make_user("a@example.com")).status_code == 404


def test_assigned_to_filter(case_id, make_user):
    reviewer = make_user("a@example.com")

    def ids(**params):
        page = client.get("/api/v1/cases", params=params).json()
        return [c["id"] for c in page["items"]]

    assert ids(assigned_to="unassigned") == [case_id]
    assert ids(assigned_to=reviewer) == []

    assign(case_id, reviewer)
    assert ids(assigned_to="unassigned") == []
    assert ids(assigned_to=reviewer) == [case_id]
    assert (
        client.get("/api/v1/cases", params={"assigned_to": "me"}).status_code
        == 422
    )


def test_reviewer_list_has_only_active_reviewers(make_user):
    active = make_user("a@example.com", name="Amal")
    make_user("b@example.com", status="inactive")
    make_user("c@example.com", status="suspended")
    make_user("d@example.com", role="analyst")
    make_user("e@example.com", role="admin")

    response = client.get("/api/v1/users", params={"role": "reviewer"})
    assert response.status_code == 200
    assert response.json() == [
        {"id": active, "full_name": "Amal", "role": "reviewer"}
    ]
    assert client.get("/api/v1/users").status_code == 422
    assert client.get("/api/v1/users", params={"role": "admin"}).status_code == 422
