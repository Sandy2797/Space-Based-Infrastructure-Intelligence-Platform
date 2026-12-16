from typing import Literal

from pydantic import BaseModel


class ReviewerSummary(BaseModel):
    id: str
    full_name: str | None
    role: Literal["reviewer"] = "reviewer"
