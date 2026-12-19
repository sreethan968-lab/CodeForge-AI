"""Provider and AI retrieval API models."""

from typing import Literal

from pydantic import BaseModel

from app.models.search import SearchResult


class ProviderStatus(BaseModel):
    llm_provider: str
    llm_model: str
    llm_available: bool
    embedding_provider: str
    embedding_model: str
    embedding_available: bool
    qdrant_url: str
    qdrant_configured: bool
    llm_num_ctx: int
    llm_num_predict: int
    llm_max_context_chars: int
    llm_temperature: float
    openai_enabled: bool
    openai_model: str
    openai_configured: bool


class EmbeddingSummary(BaseModel):
    repository_id: str
    indexed_chunks: int
    skipped_chunks: int
    provider: str
    model: str
    dimensions: int | None
    duration_ms: float = 0
    more_chunks_available: bool = False


class Citation(BaseModel):
    repository_id: str
    path: str
    object_id: str
    language: str
    start_line: int
    end_line: int
    snippet: str


class RAGResponse(BaseModel):
    repository_id: str
    answer: str
    citations: list[Citation]
    provider: str
    model: str
    retrieval_mode: Literal["hybrid", "lexical", "none"]
    retrieval_ms: float = 0
    generation_ms: float = 0
    context_chars: int = 0
    verification_report: dict[str, object] | None = None
    retry_count: int = 0
    sufficient_evidence: bool | None = None
    abstained: bool = False
    evidence_status: str | None = None
    quality: float = 0.0
    missing_entities: list[dict[str, object]] = []
    incomplete_entities: list[dict[str, object]] = []
    supported_entities: list[dict[str, object]] = []
    blocking_claims: list[dict[str, object]] = []
    retrieval_trace: list[dict[str, object]] = []
    evidence_assessment: dict[str, object] | None = None
