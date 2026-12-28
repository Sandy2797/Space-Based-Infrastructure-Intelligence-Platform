import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.case import CaseDB
from app.models.user import UserDB


def make_user(**overrides):
    return UserDB(
        **{
            "email": "reviewer@example.com",
            "hashed_password": "test-hash-not-a-real-password",
            "role": "reviewer",
            **overrides,
        }
    )


def test_user_defaults_and_normalised_email(isolated_database):
    with Session(isolated_database) as db:
        user = make_user(email="  Reviewer@Example.COM ")
        db.add(user)
        db.commit()

        assert len(user.id) == 36
        assert user.email == "reviewer@example.com"
        assert user.status == "inactive"
        assert user.token_version == 0
        assert user.can_authenticate is False
        assert user.created_at is not None


@pytest.mark.parametrize(
    "overrides",
    [
        {"role": "manager"},
        {"role": None},
        {"hashed_password": None},
        {"status": "deleted"},
        {"token_version": -1},
    ],
)
def test_invalid_user_is_rejected(isolated_database, overrides):
    with Session(isolated_database) as db:
        db.add(make_user(**overrides))
        with pytest.raises(IntegrityError):
            db.commit()


def test_email_is_unique_regardless_of_case(isolated_database):
    with Session(isolated_database) as db:
        db.add(make_user())
        db.commit()
        db.add(make_user(email="REVIEWER@example.com"))
        with pytest.raises(IntegrityError):
            db.commit()


def test_case_cannot_be_assigned_to_an_unknown_user(isolated_database):
    with Session(isolated_database) as db:
        db.add(
            CaseDB(
                id="case-1",
                detection_id="no-detection",
                status="new",
                recommendation={},
                permit_status="not_applicable",
                assigned_reviewer_id="no-such-user",
            )
        )
        with pytest.raises(IntegrityError):
            db.commit()


@pytest.mark.parametrize(
    "status, allowed",
    [("active", True), ("inactive", False), ("suspended", False)],
)
def test_only_active_accounts_can_authenticate(
    isolated_database, status, allowed
):
    with Session(isolated_database) as db:
        user = make_user(status=status)
        db.add(user)
        db.commit()

        assert user.can_authenticate is allowed
