"""Data models for repository intelligence."""

from pydantic import BaseModel, Field


class RepositoryImportRequest(BaseModel):
    url: str = Field(min_length=1, max_length=500)


class RepositoryMetadata(BaseModel):
    id: str
    name: str
    owner: str
    url: str
    branch: str
    total_files: int = 0
    languages: dict[str, int] = Field(default_factory=dict)
    status: str = "imported"
    head_commit: str | None = None
