"""Read-only, repository-grounded assistant behavior without a model provider."""

from pathlib import Path

from app.models.assistant import AssistantResponse
from app.models.repository_file import RepositoryFile
from app.models.search import SearchResult
from app.services.search_indexer import search_repository


def answer_repository_question(
    repository_id: str,
    repository_path: Path,
    indexed_files: list[RepositoryFile],
    message: str,
) -> AssistantResponse:
    evidence: list[SearchResult] = search_repository(
        repository_id,
        repository_path,
        indexed_files,
        message,
        5,
    )

    if not evidence:
        return AssistantResponse(
            repository_id=repository_id,
            answer=(
                "No grounded matches were found. Build the Code Search index "
                "and try a query that names a symbol, path, or implementation "
                "concept visible in the repository."
            ),
            evidence=[],
        )

    locations = ", ".join(
        f"{item.path}:{item.start_line}"
        for item in evidence[:3]
    )
    answer = (
        "The strongest local matches are in "
        f"{locations}. These excerpts are repository evidence, not a "
        "verified explanation or proposed code change."
    )
    return AssistantResponse(
        repository_id=repository_id,
        answer=answer,
        evidence=evidence,
    )
