"""User request/response schemas."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, EmailStr


class UserResponse(BaseModel):
    id: UUID
    email: EmailStr
    display_name: str
    created_at: datetime

    model_config = {"from_attributes": True}


class UserSearchResult(BaseModel):
    id: UUID
    email: str
    display_name: str

    model_config = {"from_attributes": True}
