"""Disposable integration exercise for PRs 28 and 32. Never use an application DB."""
import os
from pathlib import Path
import secrets
import sys
from contextlib import contextmanager
from unittest.mock import patch

import verify_permit_postgis as permit
import verify_asset_postgis as assets
from verify_permit_postgis import require, query, say

ROOT = Path(__file__).resolve().parents[1]


def persist_and_reset(engine):
    from fastapi.testclient import TestClient
    from app.main import app
    from security.authentication.password import verify_password

    with engine.connect() as conn:
        require(query(conn, "SELECT id,email,role,status,token_version FROM users") ==
                [("fixture", "integration@example.com", "analyst", "active", 0)],
                "Existing user or initial version changed")
        for table in ("password_reset_tokens", "password_reset_rate_limits"):
            require(query(conn, f"SELECT count(*) FROM {table}") == [(0,)], "Unexpected data")
    say("PASS: existing analyst preserved at version zero, reset tables empty")
    os.environ.update(SECURITY_JWT_SECRET=secrets.token_urlsafe(48), SECURITY_ENVIRONMENT="test",
                      SECURITY_PASSWORD_RESET_URL="https://example.com/reset-password")
    new_password = secrets.token_urlsafe(32)
    with TestClient(app) as client, patch(
        "security.authentication.password_reset_tasks.send_password_reset_email",
        return_value=True,
    ) as delivery:
        response = client.post("/api/v1/auth/password-reset/request",
                               json={"email": "integration@example.com"})
        require(response.status_code == 202 and delivery.call_count == 1, "Request failed")
        response = client.post("/api/v1/auth/password-reset/confirm", json={
            "token": delivery.call_args.kwargs["token"], "new_password": new_password})
        require(response.status_code == 200, "Confirmation failed")
    with engine.connect() as conn:
        hashed, version = query(conn, "SELECT hashed_password,token_version FROM users "
                                     "WHERE id='fixture'")[0]
        require(version == 1 and verify_password(new_password, hashed), "Reset persistence failed")
        require(query(conn, "SELECT count(*) FROM password_reset_tokens WHERE used_at IS NOT NULL")
                == [(1,)], "Missing token consumption")
    say("PASS: reset API with simulated mail, committed password and version one")


@contextmanager
def temporary_target():
    if os.getenv("GITHUB_ACTIONS") == "true" and os.getenv("GITHUB_JOB") == "tests":
        # The CI service has already pulled this image. Inspect only our own
        # never-started template, then let the verifier start a fresh cluster.
        template = permit.run("docker", "create", "--pull=never", "postgis/postgis:16-3.4")
        try:
            with patch.object(permit, "SOURCE", template), permit.isolated_database() as target:
                yield target
        finally:
            permit.run("docker", "rm", "--volumes", template)
    else:
        with permit.isolated_database() as target:
            yield target


def main():
    from alembic import command
    from alembic.config import Config
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT))
    cfg = Config("alembic.ini")
    head = permit.validate_chain(cfg)
    require(head == "e7c4a9b21d63", "Unexpected rehearsal head")
    with temporary_target() as target:
        permit.configure(*target[:3])
        from app.db.database import engine
        try:
            permit.check_target(engine, target)
            command.upgrade(cfg, "de91b603ad72")
            with engine.begin() as conn:
                conn.exec_driver_sql("""
                    INSERT INTO users(id,email,role,status,hashed_password,created_at,updated_at)
                    VALUES ('fixture','integration@example.com','analyst','active','unused',now(),now())
                """)
            command.upgrade(cfg, head)
            permit.check_target(engine, target)
            persist_and_reset(engine)
            permit.exercise(engine)
            assets.exercise(engine)
        finally:
            engine.dispose()
    say("VERIFIED: Week 21F integration and cleanup OK")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        sys.exit("Rehearsal failed: " + str(exc).replace(permit.PASSWORD, "[hidden]")[:600])
