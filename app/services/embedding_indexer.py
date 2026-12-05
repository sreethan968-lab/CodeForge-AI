"""Real embedding generation and hybrid repository retrieval."""

import hashlib
import json
import subprocess
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from app.core.database import get_connection
from app.core.config import settings
from app.models.ai import EmbeddingSummary, RAGResponse, Citation
from app.models.repository_file import RepositoryFile
from app.services.ai_provider import (
    cosine_similarity,
    ensure_qdrant_collection,
    embedding_available,
    generate_answer,
    generate_embedding,
    llm_available,
    qdrant_available,
    search_qdrant,
    upsert_qdrant_point,
)
from app.services.file_reader import read_file_content
from app.services.search_indexer import search_repository


CHUNK_LINES = 40
CHUNK_OVERLAP = 8


def chunk_content(content: str) -> list[tuple[int, int, str]]:
    lines = content.splitlines()
    if not lines:
        return []

    chunks: list[tuple[int, int, str]] = []
    start = 0
    while start < len(lines):
        end = min(len(lines), start + CHUNK_LINES)
        chunks.append((
            start + 1,
            end,
            "\n".join(lines[start:end]),
        ))
        if end == len(lines):
            break
        start = max(start + 1, end - CHUNK_OVERLAP)
    return chunks


def delete_stale_embeddings(repository_id: str) -> None:
    with get_connection() as connection:
        connection.execute(
            "DELETE FROM repository_embeddings WHERE repository_id = ?",
            (repository_id,),
        )


def index_embeddings(
    repository_id: str,
    repository_path: Path,
    files: list[RepositoryFile],
) -> EmbeddingSummary:
    if not embedding_available():
        raise RuntimeError(
            "The configured embedding provider is unavailable. "
            "Configure Ollama or an OpenAI-compatible embedding endpoint."
        )

    delete_stale_embeddings(repository_id)
    indexed = 0
    skipped = 0
    dimensions: int | None = None

    with get_connection() as connection:
        for file in files:
            if not file.is_readable:
                skipped += 1
                continue
            try:
                content = read_file_content(repository_path, file)
                chunks = chunk_content(content.content)
            except (
                ValueError,
                subprocess.TimeoutExpired,
                subprocess.CalledProcessError,
            ):
                skipped += 1
                continue

            for start_line, end_line, snippet in chunks:
                vector = generate_embedding(snippet)
                dimensions = len(vector)

                connection.execute(
                    """
                    INSERT INTO repository_embeddings (
                        repository_id, path, object_id, start_line, end_line,
                        provider, model, dimensions, embedding
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        repository_id,
                        file.path,
                        file.object_id,
                        start_line,
                        end_line,
                        settings.embedding_provider,
                        settings.embedding_model,
                        dimensions,
                        json.dumps(vector),
                    ),
                )

                if qdrant_available():
                    ensure_qdrant_collection(dimensions)
                    point_key = (
                        f"{repository_id}:{file.path}:{file.object_id}:"
                        f"{start_line}:{end_line}"
                    )
                    upsert_qdrant_point(
                        str(uuid5(NAMESPACE_URL, point_key)),
                        vector,
                        {
                            "repository_id": repository_id,
                            "path": file.path,
                            "object_id": file.object_id,
                            "language": file.language,
                            "start_line": start_line,
                            "end_line": end_line,
                            "snippet": snippet,
                        },
                    )

                indexed += 1

    return EmbeddingSummary(
        repository_id=repository_id,
        indexed_chunks=indexed,
        skipped_chunks=skipped,
        provider=settings.embedding_provider,
        model=settings.embedding_model,
        dimensions=dimensions,
    )


def list_embeddings(
    repository_id: str,
) -> list[dict[str, object]]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT repository_id, path, object_id, start_line, end_line,
                   provider, model, dimensions, embedding
            FROM repository_embeddings
            WHERE repository_id = ?
            """,
            (repository_id,),
        ).fetchall()
    return [dict(row) for row in rows]


def retrieve_hybrid(
    repository_id: str,
    repository_path: Path,
    files: list[RepositoryFile],
    query: str,
    limit: int = 8,
) -> tuple[str, list[Citation]]:
    lexical = search_repository(
        repository_id,
        repository_path,
        files,
        query,
        limit,
    )

    embeddings = list_embeddings(repository_id)
    if not embedding_available() or not embeddings:
        return "lexical", [
            Citation(
                repository_id=item.repository_id,
                path=item.path,
                object_id=item.object_id,
                language=item.language,
                start_line=item.start_line,
                end_line=item.start_line,
                snippet=item.snippet,
            )
            for item in lexical
        ]

    query_vector = generate_embedding(query)
    ranked: list[tuple[float, dict[str, object]]] = []
    for row in embeddings:
        vector = json.loads(str(row["embedding"]))
        score = cosine_similarity(query_vector, vector)
        ranked.append((score, row))
    ranked.sort(key=lambda item: (-item[0], str(item[1]["path"])))

    citations: list[Citation] = []
    seen: set[tuple[str, int]] = set()
    for item in lexical[:limit // 2]:
        key = (item.path, item.start_line)
        if key in seen:
            continue
        seen.add(key)
        citations.append(Citation(
            repository_id=item.repository_id,
            path=item.path,
            object_id=item.object_id,
            language=item.language,
            start_line=item.start_line,
            end_line=item.start_line,
            snippet=item.snippet,
        ))

    for score, row in ranked[:limit]:
        if score <= 0:
            continue
        key = (str(row["path"]), int(row["start_line"]))
        if key in seen:
            continue
        seen.add(key)
        citations.append(Citation(
            repository_id=repository_id,
            path=str(row["path"]),
            object_id=str(row["object_id"]),
            language=next(
                (file.language for file in files if file.path == row["path"]),
                "Unknown",
            ),
            start_line=int(row["start_line"]),
            end_line=int(row["end_line"]),
            snippet=str(row["embedding"])[:0] + "",
        ))

    if citations:
        for index, citation in enumerate(citations):
            file = next(
                (file for file in files if file.path == citation.path),
                None,
            )
            if file is not None:
                try:
                    content = read_file_content(repository_path, file)
                    lines = content.content.splitlines()
                    start = max(0, citation.start_line - 1)
                    end = min(len(lines), citation.end_line)
                    citations[index].snippet = "\n".join(lines[start:end])
                except (
                    ValueError,
                    subprocess.TimeoutExpired,
                    subprocess.CalledProcessError,
                ):
                    pass

    return "hybrid", citations[:limit]


def answer_with_rag(
    repository_id: str,
    repository_path: Path,
    files: list[RepositoryFile],
    question: str,
) -> RAGResponse:
    mode, citations = retrieve_hybrid(
        repository_id,
        repository_path,
        files,
        question,
    )

    if not citations:
        return RAGResponse(
            repository_id=repository_id,
            answer="No repository evidence was retrieved. Build the search or embedding index and refine the query.",
            citations=[],
            provider=settings.llm_provider,
            model=settings.llm_model,
            retrieval_mode="none",
        )

    if not llm_available():
        locations = ", ".join(
            f"{item.path}:{item.start_line}"
            for item in citations[:5]
        )
        return RAGResponse(
            repository_id=repository_id,
            answer=(
                "No LLM is available. Grounded evidence was retrieved from "
                f"{locations}; the answer is not synthesized."
            ),
            citations=citations,
            provider=settings.llm_provider,
            model=settings.llm_model,
            retrieval_mode=mode,
        )

    answer = generate_answer(
        question,
        [
            (item.path, item.start_line, item.snippet)
            for item in citations
        ],
    )
    return RAGResponse(
        repository_id=repository_id,
        answer=answer,
        citations=citations,
        provider=settings.llm_provider,
        model=settings.llm_model,
        retrieval_mode=mode,
    )
