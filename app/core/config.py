"""Environment-backed settings. No secrets belong in source."""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

DEFAULT_CORS_ORIGINS = (
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)
DEFAULT_TRUSTED_HOSTS = (
    "localhost",
    "127.0.0.1",
    "::1",
    "test",
    "testserver",
)


def _csv_setting(name: str, default: tuple[str, ...]) -> tuple[str, ...]:
    raw = os.getenv(name, ",".join(default))
    return tuple(item.strip() for item in raw.split(",") if item.strip())


def _cors_origins() -> list[str]:
    return list(_csv_setting("CORS_ORIGINS", DEFAULT_CORS_ORIGINS))


@dataclass(frozen=True)
class Settings:
    app_env: str = os.getenv("APP_ENV", "development").strip().lower()
    app_name: str = os.getenv("APP_NAME", "CODEFORGE AI")
    app_version: str = os.getenv("APP_VERSION", "0.1.0")
    host: str = os.getenv("HOST", "127.0.0.1")
    port: int = int(os.getenv("PORT", "8000"))
    api_token: str = os.getenv("CODEFORGE_API_TOKEN", "").strip()
    cors_origins: tuple[str, ...] = tuple(_cors_origins())
    trusted_hosts: tuple[str, ...] = _csv_setting(
        "TRUSTED_HOSTS",
        DEFAULT_TRUSTED_HOSTS,
    )
    data_dir: Path = Path(
        os.getenv(
            "CODEFORGE_DATA_DIR",
            str(Path(__file__).resolve().parents[2] / "workspace"),
        )
    ).resolve()
    max_request_bytes: int = int(os.getenv("MAX_REQUEST_BYTES", "65536"))
    max_repositories: int = int(os.getenv("MAX_REPOSITORIES", "5"))
    max_repository_size_mb: int = int(
        os.getenv("MAX_REPOSITORY_SIZE_MB", "100")
    )
    max_repository_files: int = int(
        os.getenv("MAX_REPOSITORY_FILES", "10000")
    )
    # Optional read-only token for public GitHub repository metadata. It is
    # backend-only: never sent to the browser, logged, or placed in clone URLs.
    github_token: str = os.getenv("GITHUB_TOKEN", "").strip()
    max_embedding_chunks_per_request: int = int(
        os.getenv("MAX_EMBEDDING_CHUNKS_PER_REQUEST", "5")
    )
    max_embedding_chars: int = int(
        os.getenv("MAX_EMBEDDING_CHARS", "8000")
    )
    import_limit_per_hour: int = int(
        os.getenv("IMPORT_LIMIT_PER_HOUR", "20")
    )
    auth_limit_per_15_minutes: int = int(
        os.getenv("AUTH_LIMIT_PER_15_MINUTES", "10")
    )
    ai_limit_per_minute: int = int(os.getenv("AI_LIMIT_PER_MINUTE", "8"))
    request_limit_per_minute: int = int(
        os.getenv("REQUEST_LIMIT_PER_MINUTE", "180")
    )
    provider_request_timeout_seconds: float = float(
        os.getenv("PROVIDER_REQUEST_TIMEOUT_SECONDS", "45")
    )
    import_timeout_seconds: int = int(os.getenv("IMPORT_TIMEOUT_SECONDS", "120"))
    embedding_request_timeout_seconds: float = float(
        os.getenv("EMBEDDING_REQUEST_TIMEOUT_SECONDS", "20")
    )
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
    # Embeddings are intentionally retained on the local Nomic model for both
    # inference providers. Do not route repository embeddings to a cloud LLM
    # provider without explicit, separate authorization.
    embedding_provider_locked_to_ollama: bool = (
        os.getenv("EMBEDDING_PROVIDER_LOCKED_TO_OLLAMA", "true").strip().lower()
        == "true"
    )
    # Optional OpenAI LLM provider. Disabled by default so no repository
    # content is ever sent to a cloud provider without explicit authorization.
    openai_enabled: bool = (
        os.getenv("OPENAI_ENABLED", "false").strip().lower() == "true"
    )
    openai_base_url: str = os.getenv(
        "OPENAI_BASE_URL", "https://api.openai.com/v1"
    ).rstrip("/")
    openai_api_key: str = os.getenv("OPENAI_API_KEY", "")
    # Selectable via environment; never hard-code an assumed-available model.
    openai_model: str = os.getenv("OPENAI_MODEL", "")
    openai_request_timeout_seconds: float = float(
        os.getenv("OPENAI_REQUEST_TIMEOUT_SECONDS", "45")
    )
    openai_max_retries: int = int(os.getenv("OPENAI_MAX_RETRIES", "3"))
    qdrant_url: str = os.getenv("QDRANT_URL", "http://127.0.0.1:6333").rstrip("/")
    qdrant_api_key: str = os.getenv("QDRANT_API_KEY", "")
    qdrant_collection: str = os.getenv("QDRANT_COLLECTION", "codeforge")


settings = Settings()
