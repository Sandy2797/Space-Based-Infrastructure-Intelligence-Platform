"""Real PostgreSQL concurrency tests for password-reset throttling.

These tests intentionally use independent SQLAlchemy sessions/connections and
synchronize workers at a barrier so requests contend for the same advisory lock.
"""

from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import os
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.db.database import Base
from app.models.password_reset_rate_limit import PasswordResetRateLimitDB
from security.authentication.password_reset_rate_limit import (
    EMAIL_LIMIT,
    IP_LIMIT,
    record_password_reset_attempt,
)


@pytest.fixture(scope="module")
def postgres_engine():
    url = os.getenv("TEST_POSTGRES_URL")
    if not url:
        pytest.skip("TEST_POSTGRES_URL is required for PostgreSQL concurrency tests.")

    engine = create_engine(
        url,
        pool_size=30,
        max_overflow=0,
        pool_pre_ping=True,
    )
    if engine.dialect.name != "postgresql":
        pytest.fail("TEST_POSTGRES_URL must point to PostgreSQL.")

    Base.metadata.create_all(
        bind=engine,
        tables=[PasswordResetRateLimitDB.__table__],
    )
    with engine.begin() as connection:
        connection.execute(text("DELETE FROM password_reset_rate_limits"))

    yield engine

    with engine.begin() as connection:
        connection.execute(text("DELETE FROM password_reset_rate_limits"))
    Base.metadata.drop_all(
        bind=engine,
        tables=[PasswordResetRateLimitDB.__table__],
    )
    engine.dispose()


def _run_simultaneously(engine, attempts, *, email_for, ip_for):
    barrier = Barrier(len(attempts))
    secret = "integration-test-secret-that-is-long-enough"
    timestamp = datetime.now(timezone.utc)

    def attempt(index):
        with Session(engine) as db:
            isolation = db.scalar(text("SHOW transaction_isolation"))
            assert isolation == "read committed"
            barrier.wait(timeout=20)
            allowed = record_password_reset_attempt(
                db,
                secret=secret,
                email=email_for(index),
                client_ip=ip_for(index),
                now=timestamp,
            )
            db.commit()
            return allowed

    with ThreadPoolExecutor(max_workers=len(attempts)) as executor:
        return list(executor.map(attempt, attempts))


def test_concurrent_requests_cannot_exceed_email_limit(postgres_engine):
    marker = uuid4().hex
    count = EMAIL_LIMIT + 7

    results = _run_simultaneously(
        postgres_engine,
        range(count),
        email_for=lambda _index: f"same-{marker}@example.test",
        ip_for=lambda index: f"192.0.2.{index + 1}",
    )

    assert sum(results) == EMAIL_LIMIT


def test_concurrent_requests_cannot_exceed_ip_limit(postgres_engine):
    marker = uuid4().hex
    count = IP_LIMIT + 7

    results = _run_simultaneously(
        postgres_engine,
        range(count),
        email_for=lambda index: f"user-{index}-{marker}@example.test",
        ip_for=lambda _index: "198.51.100.77",
    )

    assert sum(results) == IP_LIMIT
