"""Disposable hosted CI only. No published ports."""
import os
import httpx

with httpx.Client(base_url="http://api:8080", timeout=15) as api:
    assert api.get("/health").json()["status"] == "healthy"
    assert "text/html" in api.get("/access").headers["content-type"]
    assert api.get("/explore").status_code == 307
    assert api.get("/api/v1/cases").status_code == 401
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
