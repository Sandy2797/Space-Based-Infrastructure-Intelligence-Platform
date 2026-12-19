import pytest

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.database import engine, get_db
from app.main import app


@pytest.fixture
def postgres_connection():
    # Fail safely if the application is not configured for the
    # dedicated PostgreSQL integration-test database.
    if engine.dialect.name != "postgresql":
        pytest.fail(
            "Integration tests require PostgreSQL; "
            f"got {engine.dialect.name!r}"
        )

    if engine.url.database != "space_infra_test":
        pytest.fail(
            "Integration tests may only use space_infra_test; "
            f"got {engine.url.database!r}"
        )

    connection = engine.connect()
    transaction = connection.begin()

    try:
        yield connection
    finally:
        if transaction.is_active:
            transaction.rollback()
        connection.close()


@pytest.fixture
def postgres_client(postgres_connection):
    def override_get_db():
        with Session(
            bind=postgres_connection,
            join_transaction_mode="create_savepoint",
        ) as db:
            yield db

    app.dependency_overrides[get_db] = override_get_db

    try:
        with TestClient(app) as client:
            yield client
    finally:
        app.dependency_overrides.pop(get_db, None)