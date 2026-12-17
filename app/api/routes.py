"""Public Day 1 routes: service identity and health."""

from fastapi import APIRouter

from app.core.config import settings
from app.models.evaluation import EvaluationSummary
from app.services.evaluation_service import get_evaluation_summary
from app.models.ai import ProviderStatus
from app.services.ai_provider import (
    embedding_available,
    llm_available,
    openai_configured,
    qdrant_available,
    safe_service_origin,
)

router = APIRouter()


@router.get("/")
def root() -> dict[str, str]:
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "status": "ok",
    }


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/evaluation/summary", response_model=EvaluationSummary)
def evaluation_summary() -> EvaluationSummary:
    return get_evaluation_summary()


@router.get("/providers/status", response_model=ProviderStatus)
def providers_status() -> ProviderStatus:
    return ProviderStatus(
        llm_provider=settings.llm_provider,
        llm_model=settings.llm_model,
        llm_available=llm_available(),
        embedding_provider=settings.embedding_provider,
        embedding_model=settings.embedding_model,
        embedding_available=embedding_available(),
        qdrant_url=safe_service_origin(settings.qdrant_url),
        qdrant_configured=qdrant_available(),
        llm_num_ctx=settings.llm_num_ctx,
        llm_num_predict=settings.llm_num_predict,
        llm_max_context_chars=settings.llm_max_context_chars,
        llm_temperature=settings.llm_temperature,
        openai_enabled=settings.openai_enabled,
        openai_model=settings.openai_model,
        openai_configured=openai_configured(),
    )
