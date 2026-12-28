"""Exercise the ASGI app in a separate, disposable in-memory test process."""
import os
import secrets
for key in ("CLOUD_DATABASE_URL", "DB_PASSWORD", "PILOT_MIGRATION_URL"):
    os.environ.pop(key, None)
os.environ.update(DATABASE_URL="sqlite://", SECURITY_JWT_SECRET=secrets.token_hex(48), SECURITY_ENVIRONMENT="test")
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool
from fastapi.testclient import TestClient
from app.db.database import get_db
from app.models.monitoring_area import MonitoringAreaDB
from app.models.asset_source import Registry
from app.models.user import UserDB
from security.authentication.password import hash_password
from cloud.web import application

engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
UserDB.__table__.create(engine)
MonitoringAreaDB.__table__.create(engine)
Registry.metadata.create_all(engine)
os.environ["VERCEL_ENV"] = "production"
pw = secrets.token_urlsafe(36)
with Session(engine) as db:
    db.add(UserDB(email="review@example.org", role="admin", status="active", hashed_password=hash_password(pw)))
    db.add(MonitoringAreaDB(id=9, name="Test area", crs="EPSG:4326", geometry={"type":"Polygon","coordinates":[[[31.55,29.9],[31.55,30.15],[31.85,30.15],[31.85,29.9],[31.55,29.9]]]}))
    db.commit()

def session():
    with Session(engine, expire_on_commit=False) as db:
        yield db

app = application(web=None)
app.dependency_overrides[get_db] = session
client = TestClient(app)
path = "/api/v1/asset-reviews/area-9"
assert client.get(path).status_code == 401
assert client.post("/api/v1/detections",json={}).status_code == 403
r = client.post("/api/v1/auth/login", json={"email":"review@example.org","password":pw})
assert r.status_code == 200
client.headers["Authorization"] = "Bearer " + r.json()["access_token"]
assert client.get("/api/v1/auth/me").json()["role"] == "admin"
assert client.get("/api/v1/pilot-imagery").status_code == 200
assert client.get("/api/v1/pilot-imagery/2022.webp").headers["content-type"] == "image/webp"
data = client.get(path).json()
assert len(data["sites"]) == 20
body = dict(snapshot=data["snapshot"], id=data["sites"][0]["id"], status="Held", evidence="Isolated test", previous=0)
assert client.post(path+"/decisions",json=body).status_code == 201
assert client.post(path+"/decisions",json=body).status_code == 409
assert client.post(path+"/decisions",json=dict(body,status="Approved")).status_code == 422
assert len(client.get(path).json()["history"]) == 1
print("Isolated HTTP flow passed: login, private image, review, history, stale update and approval rejection")
