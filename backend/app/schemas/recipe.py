"""Recipe request/response schemas."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator


class IngredientItem(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    quantity: str = Field(default="", max_length=50)
    unit: str = Field(default="", max_length=50)

    @field_validator("quantity", "unit", mode="before")
    @classmethod
    def coerce_none_to_empty(cls, v: object) -> str:
        return "" if v is None else str(v)


class InstructionStep(BaseModel):
    step: int = Field(..., ge=1)
    text: str = Field(..., min_length=1, max_length=2000)


class RecipeCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str | None = Field(None, max_length=2000)
    ingredients: list[IngredientItem] = Field(..., min_length=1)
    instructions: list[InstructionStep] = Field(..., min_length=1)
    cuisine_type: str | None = Field(None, max_length=50)
    prep_time_minutes: int | None = Field(None, ge=0)
    cook_time_minutes: int | None = Field(None, ge=0)
    servings: int | None = Field(None, ge=1)
    difficulty: Literal["easy", "medium", "hard"] | None = None
    image_url: str | None = Field(None, max_length=500)


class RecipeUpdate(BaseModel):
    """Partial update — all fields optional."""

    name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None, max_length=2000)
    ingredients: list[IngredientItem] | None = None
    instructions: list[InstructionStep] | None = None
    cuisine_type: str | None = Field(None, max_length=50)
    prep_time_minutes: int | None = Field(None, ge=0)
    cook_time_minutes: int | None = Field(None, ge=0)
    servings: int | None = Field(None, ge=1)
    difficulty: Literal["easy", "medium", "hard"] | None = None
    image_url: str | None = Field(None, max_length=500)


class RecipeResponse(BaseModel):
    id: UUID
    user_id: UUID
    name: str
    description: str | None
    ingredients: list[IngredientItem]
    instructions: list[InstructionStep]
    cuisine_type: str | None
    prep_time_minutes: int | None
    cook_time_minutes: int | None
    servings: int | None
    difficulty: str | None
    image_url: str | None
    is_ai_generated: bool
    public_link_token: UUID | None
    source_url: str | None
    embedding_status: str
    created_at: datetime
    updated_at: datetime
    tags: list[str] = []  # populated from RecipeTag query

    model_config = {"from_attributes": True}


class RecipeListItem(BaseModel):
    id: UUID
    name: str
    description: str | None
    cuisine_type: str | None
    difficulty: str | None
    prep_time_minutes: int | None
    cook_time_minutes: int | None
    servings: int | None
    image_url: str | None
    is_ai_generated: bool
    updated_at: datetime
    tags: list[str] = []

    model_config = {"from_attributes": True}
