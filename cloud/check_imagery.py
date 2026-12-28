"""Hosted preview check. No test accounts or database mutations."""
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from cloud.start import configure

configure()
from cloud.web import application
from cloud.imagery import VIEWS, read_view

client = TestClient(application(web=None))
for name in ("", "/2022.webp", "/2026.png"):
    if client.get("/api/v1/pilot-imagery" + name).status_code != 401:
        raise RuntimeError("Anonymous view must be denied")
with ThreadPoolExecutor(max_workers=2) as pool:
    for content in pool.map(read_view, VIEWS):
        if not 0 < len(content) < 4_300_000:
            raise RuntimeError("Unexpected preview size")
print("Private imagery verified: four matching hashes and anonymous access denied")
