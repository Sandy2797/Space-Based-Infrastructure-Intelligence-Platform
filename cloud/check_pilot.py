"""Hosted release gate. Check real cloud reads, isolate all write tests."""
import os
from sqlalchemy import text
from cloud.start import configure

configure()
from app.db.database import SessionLocal
from app.api.asset_reviews import catalog, result
from fastapi import Response
from security.config import load_security_settings

os.environ["SECURITY_ENVIRONMENT"] = "production"
load_security_settings()
data = catalog()
assert len(data["sites"]) == 20 and sum(s["initial"] == "Held" for s in data["sites"]) == 15
with SessionLocal.begin() as db:
    db.execute(text("SET TRANSACTION READ ONLY"))
    assert db.scalar(text("SELECT current_database()")) == "space_infra_pilot"
    expected = "pilot_prod_21k" if os.getenv("VERCEL_ENV") == "production" else "pilot_web_21k"
    assert db.scalar(text("SELECT current_user")) == expected
    assert db.scalar(text("SELECT version_num FROM alembic_version")) == "f031be97a2c4"
    assert db.scalar(text("SELECT count(*) FROM users WHERE role='admin' AND status='active'")) >= 1
    assert db.scalar(text("SELECT NOT has_schema_privilege(current_user,'public','CREATE')"))
    for seq in ("asset_source_versions_id_seq", "asset_source_decisions_id_seq"):
        assert db.scalar(text("SELECT has_sequence_privilege(current_user,:seq,'USAGE')"), {"seq":seq})
    if expected == "pilot_prod_21k":
        assert not db.scalar(text("SELECT has_table_privilege(current_user,'users','UPDATE')"))
    for site in data["sites"]:
        import json
        assert db.scalar(text("SELECT ST_Covers(geometry,ST_SetSRID(ST_GeomFromGeoJSON(:g),4326)) FROM monitoring_areas WHERE id=9"), {"g": json.dumps(site["geometry"])})
    assert result(db, data, Response())["snapshot"] == data["snapshot"]
    for name in ("asset_source_versions", "asset_source_decisions"):
        assert db.scalar(text("SELECT has_table_privilege(current_user,:name,'INSERT')"), {"name": name})
print("Cloud read-only checks passed: 20 civilian sites, coverage, history and permissions")
