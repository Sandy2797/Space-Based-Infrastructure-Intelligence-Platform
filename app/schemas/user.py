from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field


UserRole = Literal["admin", "analyst", "reviewer"]
UserStatus = Literal["active", "inactive", "suspended"]


class ReviewerSummary(BaseModel):
    id: str
    full_name: str | None
    role: Literal["reviewer"] = "reviewer"


class UserDirectoryEntry(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: EmailStr
    full_name: str | None
    role: UserRole
    status: UserStatus
    created_at: datetime


class UserStatusUpdateRequest(BaseModel):
    status: UserStatus


class UserRoleUpdateRequest(BaseModel):
    role: UserRole
