import hmac
import re

from dataclasses import dataclass
from enum import Enum

from security.integrity.hashing import calculate_sha256


class IntegrityStatus(str, Enum):
    VERIFIED = "verified"
    MISMATCH = "mismatch"
    MISSING = "missing"
    ERROR = "error"


@dataclass(frozen=True)
class IntegrityResult:
    status: IntegrityStatus
    expected_sha256: str
    actual_sha256: str | None = None

    @property
    def is_verified(self):
        return self.status == IntegrityStatus.VERIFIED


def verify_file_integrity(file_path, expected_sha256):
    """
    Recalculate SHA-256 and compare it
    with the previously registered digest.
    """

    if (
        not isinstance(expected_sha256, str)
        or not re.fullmatch(r"[a-fA-F0-9]{64}", expected_sha256)
    ):
        raise ValueError("Invalid SHA-256 digest.")

    try:
        actual = calculate_sha256(file_path)

    except FileNotFoundError:
        return IntegrityResult(
            IntegrityStatus.MISSING,
            expected_sha256.lower(),
        )

    except (OSError, ValueError):
        return IntegrityResult(
            IntegrityStatus.ERROR,
            expected_sha256.lower(),
        )

    matched = hmac.compare_digest(
        actual,
        expected_sha256.lower(),
    )

    return IntegrityResult(
        IntegrityStatus.VERIFIED if matched else IntegrityStatus.MISMATCH,
        expected_sha256.lower(),
        actual,
    )