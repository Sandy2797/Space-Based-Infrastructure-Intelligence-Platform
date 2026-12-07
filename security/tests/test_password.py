import pytest

from security.authentication.password import (
    hash_password,
    verify_password,
    password_needs_rehash,
)


def test_password_hashing():
    password = "TestPassword123!"
    hashed = hash_password(password)

    assert hashed != password
    assert hashed.startswith("$argon2id$")


def test_correct_password():
    hashed = hash_password("TestPassword123!")

    assert verify_password("TestPassword123!", hashed) is True


def test_incorrect_password():
    hashed = hash_password("TestPassword123!")

    assert verify_password("WrongPassword!", hashed) is False


def test_invalid_hash():
    assert verify_password("TestPassword123!", "invalid_hash") is False


def test_empty_password_rejected():
    with pytest.raises(ValueError):
        hash_password("")


def test_rehash_check():
    hashed = hash_password("TestPassword123!")

    assert password_needs_rehash(hashed) is False