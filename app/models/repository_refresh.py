"""Repository revision check and refresh response models."""

from pydantic import BaseModel


class RepositoryRevisionStatus(BaseModel):
    repository_id: str
    branch: str
    indexed_commit: str | None
    latest_commit: str | None
    update_available: bool


class RepositoryRefreshSummary(BaseModel):
    repository_id: str
    previous_commit: str | None
    current_commit: str
    changed_files: int
    deleted_files: int
    unchanged_files: int
    symbols_reindexed: int
    search_documents_updated: int
    embeddings_indexed: int
    embedding_status: str
    warnings: list[str]
