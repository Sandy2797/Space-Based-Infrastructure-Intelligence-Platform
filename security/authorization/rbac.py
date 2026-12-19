from enum import Enum


class Role(str, Enum):
    ADMIN = "admin"
    ANALYST = "analyst"
    REVIEWER = "reviewer"


def normalize_role(value: str | Role) -> Role | None:
    try:
        return Role(value)
    except (TypeError, ValueError):
        return None


def has_role(user, allowed_roles: set[Role]) -> bool:
    role = normalize_role(getattr(user, "role", None))
    return role in allowed_roles if role is not None else False
