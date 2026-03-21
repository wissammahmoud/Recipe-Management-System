"""AI feature request/response schemas."""

from pydantic import BaseModel, Field


class AIGenerateRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=1000)
    ingredients: list[str] | None = None


class AIParseRequest(BaseModel):
    raw_text: str = Field(..., min_length=1, max_length=10000)


class RecipeQARequest(BaseModel):
    question: str = Field(..., min_length=1, max_length=500)


class ImportUrlRequest(BaseModel):
    url: str = Field(..., min_length=1, max_length=2000)  # validated further in route


class JobResponse(BaseModel):
    job_id: str


class JobStatusResponse(BaseModel):
    job_id: str
    status: str
    result: dict | None = None
    error: str | None = None
