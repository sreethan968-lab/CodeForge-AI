"""Model-generated, review-only agent draft models."""

from typing import Literal

from pydantic import BaseModel

from app.models.search import SearchResult


class AgentDraftRequest(BaseModel):
    kind: Literal["debug", "refactor", "test"]
    query: str


class AgentDraft(BaseModel):
    repository_id: str
    kind: Literal["debug", "refactor", "test"]
    summary: str
    draft: str
    provider: str
    model: str
    evidence: list[SearchResult]
