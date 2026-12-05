"""Public Day 1 routes: service identity and health."""

from fastapi import APIRouter

from app.core.config import settings
from app.models.evaluation import EvaluationSummary
from app.services.evaluation_service import get_evaluation_summary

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
