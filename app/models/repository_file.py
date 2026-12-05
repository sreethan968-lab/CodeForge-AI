"""Data models for indexed repository files."""

from pydantic import BaseModel, Field


class RepositoryFile(BaseModel):
    repository_id: str
    path: str
    name: str
    extension: str
    language: str
    size_bytes: int = Field(ge=0)
    object_id: str
    is_binary: bool | None = None
    is_readable: bool = True


class FileContent(BaseModel):
    path: str
    language: str
    size_bytes: int
    content: str
    line_count: int
    encoding: str = "utf-8"
