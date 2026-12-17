"""Deterministic repository-grounded assistant response models."""

from pydantic import BaseModel, Field

from app.models.search import SearchResult


class AssistantRequest(BaseModel):
    message: str = Field(min_length=2, max_length=1000)
    provider: str | None = None


class AssistantResponse(BaseModel):
    repository_id: str
    answer: str
    evidence: list[SearchResult]
