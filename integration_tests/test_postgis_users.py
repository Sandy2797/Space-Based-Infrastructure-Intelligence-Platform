import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.user import UserDB


def test_user_tables_and_constraints_on_postgres(postgres_connection):
    foreign_keys = inspect(postgres_connection).get_foreign_keys("cases")
    assert any(key["referred_table"] == "users" for key in foreign_keys)

    with Session(
        bind=postgres_connection,
        join_transaction_mode="create_savepoint",
    ) as db:
        db.add(
            UserDB(
                email="bad-status@example.com",
                hashed_password="test-hash-not-a-real-password",
                role="reviewer",
                status="deleted",
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
        db.rollback()

        db.add(
            UserDB(
                email="bad-role@example.com",
                hashed_password="test-hash-not-a-real-password",
                role="manager",
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()
