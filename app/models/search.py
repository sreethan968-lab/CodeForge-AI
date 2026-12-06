"""API models for repository code search."""

from pydantic import BaseModel, Field


class SearchResult(BaseModel):
    repository_id: str
    path: str
    object_id: str
    language: str
    score: float
    start_line: int = Field(ge=1)
    snippet: str


class SearchSummary(BaseModel):
    repository_id: str
    indexed_files: int
    skipped_files: int
