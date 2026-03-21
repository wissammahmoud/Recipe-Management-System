"""Recipe sharing request/response schemas."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, EmailStr


class ShareRequest(BaseModel):
    shared_with_email: EmailStr
    permission: Literal["view", "edit"] = "view"


class ShareResponse(BaseModel):
    id: UUID
    recipe_id: UUID
    shared_by_user_id: UUID
    shared_with_user_id: UUID
    permission: str
    created_at: datetime

    model_config = {"from_attributes": True}


class PublicLinkResponse(BaseModel):
    public_url: str
    token: UUID
