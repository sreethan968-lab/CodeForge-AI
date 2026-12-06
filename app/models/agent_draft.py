"""Model-generated, review-only agent draft models."""

from typing import Literal

from pydantic import BaseModel

from app.models.ai import Citation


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
    evidence: list[Citation]
    retrieval_ms: float = 0
    generation_ms: float = 0
    context_chars: int = 0
