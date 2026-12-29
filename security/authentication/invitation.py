"""High-entropy invitation token primitives; persistence is handled by the API layer."""

import hmac
import re
import secrets
from hashlib import sha256

_DIGEST_PATTERN = re.compile(r"^[0-9a-f]{64}$")
_TOKEN_BYTES = 32


def digest_invitation_token(token: str) -> str:
    """Return the SHA-256 digest to persist instead of a raw invitation token."""
    if not isinstance(token, str) or not token or len(token) > 512:
        raise ValueError("Invitation token must be a non-empty string of at most 512 characters.")
    try:
        encoded = token.encode("ascii")
    except UnicodeEncodeError as exc:
        raise ValueError("Invitation token must be ASCII.") from exc
    return sha256(encoded).hexdigest()


def issue_invitation_token() -> tuple[str, str]:
    """Return (raw_token, digest); only the digest should be stored."""
    raw_token = secrets.token_urlsafe(_TOKEN_BYTES)
    return raw_token, digest_invitation_token(raw_token)


def verify_invitation_token(raw_token: str, expected_digest: str) -> bool:
    """Compare a supplied token with its stored digest in constant time."""
    if not isinstance(expected_digest, str) or not _DIGEST_PATTERN.fullmatch(expected_digest):
        return False
    try:
        candidate = digest_invitation_token(raw_token)
    except ValueError:
        return False
    return hmac.compare_digest(candidate, expected_digest)
