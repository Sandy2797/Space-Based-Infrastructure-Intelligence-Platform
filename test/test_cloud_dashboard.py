import pytest
from fastapi.testclient import TestClient
from cloud.start import configure
from cloud.web import application, EXPLORER


def test_cloud_dashboard(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "index.html").write_text("workspace")
    with TestClient(application(tmp_path), follow_redirects=False) as client:
        for route in ["/", "/cases", "/cases/123", "/access", "/map", "/history"]:
            assert client.get(route).text == "workspace"
        assert client.get("/explore").headers["location"] == EXPLORER
        assert client.get("/api/v1/missing").status_code == 404
        for path in ["cases", "images", "monitoring-areas", "infrastructure-assets",
                     "asset-reviews/area-9", "detections", "auth/me"]:
            response = client.get("/api/v1/" + path)
            assert response.status_code == 401
            assert response.headers["cache-control"] == "no-store"


def test_require_separate_database(monkeypatch):
    for url in ("sqlite:///example", "postgresql://example/space_infra"):
        monkeypatch.setenv("CLOUD_DATABASE_URL", url)
        with pytest.raises(RuntimeError):
            configure()


@pytest.mark.parametrize("path", [
    "detections", "images", "monitoring-areas", "infrastructure-assets",
    "auth/password-reset/request", "auth/password-reset/confirm", "auth/password/change",
])
def test_pilot_write_boundary(monkeypatch, tmp_path, path):
    monkeypatch.setenv("VERCEL_ENV", "production")
    (tmp_path / "assets").mkdir()
    with TestClient(application(tmp_path)) as client:
        response = client.post("/api/v1/" + path, json={})
        assert response.status_code == 403
        assert response.headers["cache-control"] == "no-store"


def test_pilot_private_imagery_requires_sign_in(monkeypatch):
    monkeypatch.setenv("VERCEL_ENV", "production")
    monkeypatch.delenv("NAC_STORAGE_READER", raising=False)
    with TestClient(application(web=None)) as client:
        for suffix in ("", "/2022.webp", "/2026.png"):
            response = client.get("/api/v1/pilot-imagery" + suffix)
            assert response.status_code == 401
            assert response.headers["cache-control"] == "no-store"
