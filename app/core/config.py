"""Environment-backed settings. No secrets belong in source."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()

DEFAULT_CORS_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)


def _cors_origins() -> list[str]:
    raw = os.getenv("CORS_ORIGINS", ",".join(DEFAULT_CORS_ORIGINS))
    origins = [item.strip() for item in raw.split(",") if item.strip()]
    return origins or list(DEFAULT_CORS_ORIGINS)


@dataclass(frozen=True)
class Settings:
    app_name: str = os.getenv("APP_NAME", "CODEFORGE AI")
    app_version: str = os.getenv("APP_VERSION", "0.1.0")
    host: str = os.getenv("HOST", "127.0.0.1")
    port: int = int(os.getenv("PORT", "8000"))
    cors_origins: tuple[str, ...] = tuple(_cors_origins())
    llm_provider: str = os.getenv("LLM_PROVIDER", "none").strip().lower()
    llm_base_url: str = os.getenv("LLM_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
    llm_model: str = os.getenv("LLM_MODEL", "qwen2.5-coder:7b")
    llm_api_key: str = os.getenv("LLM_API_KEY", "")
    llm_num_ctx: int = int(os.getenv("LLM_NUM_CTX", "4096"))
    llm_num_predict: int = int(os.getenv("LLM_NUM_PREDICT", "256"))
    llm_max_context_chars: int = int(
        os.getenv("LLM_MAX_CONTEXT_CHARS", "12000")
    )
    llm_temperature: float = float(os.getenv("LLM_TEMPERATURE", "0.1"))
    embedding_provider: str = os.getenv("EMBEDDING_PROVIDER", "none").strip().lower()
    embedding_base_url: str = os.getenv(
        "EMBEDDING_BASE_URL",
        "http://127.0.0.1:11434",
    ).rstrip("/")
    embedding_model: str = os.getenv("EMBEDDING_MODEL", "nomic-embed-text")
    embedding_api_key: str = os.getenv("EMBEDDING_API_KEY", "")
    qdrant_url: str = os.getenv("QDRANT_URL", "http://127.0.0.1:6333").rstrip("/")
    qdrant_api_key: str = os.getenv("QDRANT_API_KEY", "")
    qdrant_collection: str = os.getenv("QDRANT_COLLECTION", "codeforge")


settings = Settings()
