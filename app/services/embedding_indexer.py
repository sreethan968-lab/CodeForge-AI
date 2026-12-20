"""Real embedding generation and hybrid repository retrieval."""

import json
import subprocess
from time import perf_counter
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

from app.core.database import get_connection
from app.core.config import settings
from app.models.ai import EmbeddingSummary, RAGResponse, Citation
from app.models.repository_file import RepositoryFile
from app.models.search import SearchResult
from app.services.ai_provider import (
    cosine_similarity,
    ensure_embedding_provider_allowed,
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
from app.services.search_indexer import find_snippet, search_repository, tokenize


CHUNK_LINES = 40
CHUNK_OVERLAP = 8
RRF_CONSTANT = 60
IMPLEMENTATION_TERMS = {
    "api",
    "class",
    "code",
    "embedding",
    "embeddings",
    "function",
    "functions",
    "generate",
    "generated",
    "generation",
    "implement",
    "implementation",
    "index",
    "indexing",
    "method",
    "provider",
    "providers",
    "retrieval",
    "retrieve",
    "search",
    "source",
    "storage",
    "store",
    "stored",
}
DOCUMENTATION_TERMS = {
    "architecture",
    "design",
    "document",
    "documentation",
    "documented",
    "docs",
    "guide",
    "guides",
    "progress",
    "readme",
    "roadmap",
}
SOURCE_EXTENSIONS = {
    ".c",
    ".cpp",
    ".cs",
    ".go",
    ".java",
    ".js",
    ".jsx",
    ".py",
    ".rs",
    ".ts",
    ".tsx",
}


def _query_intent(query: str) -> str:
    terms = set(tokenize(query))
    if terms & DOCUMENTATION_TERMS:
        return "documentation"
    if terms & IMPLEMENTATION_TERMS:
        return "implementation"
    return "general"


def _path_weight(
    path: str,
    intent: str,
    query_terms: set[str],
) -> float:
    normalized = path.casefold()
    filename = Path(normalized).name
    is_documentation = (
        normalized.startswith("docs/")
        or filename.startswith(("readme", "claude"))
        or Path(normalized).suffix in {".md", ".mdx", ".rst"}
    )
    parts = set(Path(normalized).parts)
    is_test = (
        "tests" in parts
        or "evaluation" in parts
        or filename.startswith("test_")
    )
    is_source = Path(normalized).suffix in SOURCE_EXTENSIONS
    is_package_initializer = filename == "__init__.py"
    is_backend_source = normalized.startswith("app/")
    is_frontend_source = normalized.startswith("frontend/src/")

    if intent == "implementation":
        if is_test:
            weight = 0.55
        elif is_package_initializer:
            weight = 0.2
        elif is_backend_source and is_source:
            weight = 2.2
        elif is_frontend_source and is_source:
            weight = 1.1
        elif is_source:
            weight = 1.6
        elif is_documentation:
            weight = 0.4
        else:
            weight = 1.0
    elif intent == "documentation":
        if is_documentation:
            weight = 1.8
        elif is_package_initializer:
            weight = 0.15
        elif is_test:
            weight = 0.4
        elif is_backend_source and is_source:
            weight = 0.35
        elif is_frontend_source and is_source:
            weight = 0.45
        elif is_source:
            weight = 0.4
        else:
            weight = 1.0
    else:
        weight = 1.0

    matching_terms = set(tokenize(Path(normalized).stem)) & query_terms
    return weight * (1.0 + 0.5 * len(matching_terms))


def _fuse_rankings(
    lexical: list[SearchResult],
    semantic: list[tuple[float, dict[str, object]]],
    current_revisions: dict[str, str],
    query: str,
    limit: int,
) -> list[dict[str, object]]:
    intent = _query_intent(query)
    query_terms = set(tokenize(query))
    candidates: dict[str, dict[str, object]] = {}

    for rank, item in enumerate(lexical, start=1):
        path = str(item.path)
        if current_revisions.get(path) != item.object_id:
            continue
        candidate = candidates.setdefault(path, {
            "path": path,
            "object_id": str(item.object_id),
            "language": str(item.language),
            "start_line": int(item.start_line),
            "end_line": int(item.start_line),
            "snippet": str(item.snippet),
            "score": 0.0,
            "source": "lexical",
        })
        candidate["score"] = float(candidate["score"]) + (
            1.0 / (RRF_CONSTANT + rank)
        )

    semantic_paths: set[str] = set()
    for score, row in semantic:
        path = str(row.get("path", ""))
        object_id = str(row.get("object_id", ""))
        if (
            score <= 0
            or not path
            or path in semantic_paths
            or current_revisions.get(path) != object_id
        ):
            continue
        semantic_paths.add(path)
        rank = len(semantic_paths)
        candidate = candidates.setdefault(path, {
            "path": path,
            "object_id": object_id,
            "language": "",
            "start_line": int(row.get("start_line", 1)),
            "end_line": int(row.get("end_line", 1)),
            "snippet": str(row.get("snippet", "")),
            "score": 0.0,
            "source": "semantic",
        })
        candidate["object_id"] = object_id
        candidate["start_line"] = int(row.get("start_line", 1))
        candidate["end_line"] = int(row.get("end_line", 1))
        candidate["snippet"] = str(row.get("snippet", ""))
        candidate["source"] = "semantic"
        candidate["score"] = float(candidate["score"]) + (
            1.0 / (RRF_CONSTANT + rank)
        )

    for candidate in candidates.values():
        candidate["score"] = float(candidate["score"]) * _path_weight(
            str(candidate["path"]),
            intent,
            query_terms,
        )

    return sorted(
        candidates.values(),
        key=lambda item: (-float(item["score"]), str(item["path"]).casefold()),
    )[:limit]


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
            "\n".join(lines[start:end])[:settings.max_embedding_chars],
        ))
        if end == len(lines):
            break
        start = max(start + 1, end - CHUNK_OVERLAP)
    return chunks


def index_embeddings(
    repository_id: str,
    repository_path: Path,
    files: list[RepositoryFile],
) -> EmbeddingSummary:
    started_at = perf_counter()
    ensure_embedding_provider_allowed()
    if not embedding_available():
        raise RuntimeError(
            "The configured embedding provider is unavailable. "
            "Configure Ollama or an OpenAI-compatible embedding endpoint."
        )

    indexed = 0
    skipped = 0
    dimensions: int | None = None
    collection_ready = False
    qdrant_enabled = qdrant_available()
    with get_connection() as connection:
        existing_rows = connection.execute(
            """
            SELECT path, object_id, start_line, end_line
            FROM repository_embeddings
            WHERE repository_id = ? AND provider = ? AND model = ?
            """,
            (
                repository_id,
                settings.embedding_provider,
                settings.embedding_model,
            ),
        ).fetchall()
        existing_keys = {
            (
                row["path"],
                row["object_id"],
                row["start_line"],
                row["end_line"],
            )
            for row in existing_rows
        }
        stored_dimensions = connection.execute(
            """
            SELECT dimensions
            FROM repository_embeddings
            WHERE repository_id = ? AND provider = ? AND model = ?
            LIMIT 1
            """,
            (
                repository_id,
                settings.embedding_provider,
                settings.embedding_model,
            ),
        ).fetchone()

    pending: list[tuple[str, str, int, int, list[float]]] = []
    more_chunks_available = False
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
                key = (
                    file.path,
                    file.object_id,
                    start_line,
                    end_line,
                )
                if key in existing_keys:
                    continue
                if len(pending) >= settings.max_embedding_chunks_per_request:
                    more_chunks_available = True
                    break

                vector = generate_embedding(snippet)
                dimensions = len(vector)
                if (
                    stored_dimensions is not None
                    and int(stored_dimensions["dimensions"]) != dimensions
                ):
                    raise RuntimeError(
                        "Embedding dimensions changed for the configured model."
                    )
                stored_dimensions = {"dimensions": dimensions}
                if qdrant_enabled:
                    if not collection_ready:
                        ensure_qdrant_collection(dimensions)
                        collection_ready = True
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
                            "provider": settings.embedding_provider,
                            "model": settings.embedding_model,
                            "start_line": start_line,
                            "end_line": end_line,
                            "snippet": snippet,
                        },
                    )
                pending.append((
                    file.path,
                    file.object_id,
                    start_line,
                    end_line,
                    vector,
                ))
                indexed += 1
            if more_chunks_available:
                break

    if pending:
        with get_connection() as connection:
            connection.executemany(
                """
                INSERT OR IGNORE INTO repository_embeddings (
                    repository_id, path, object_id, start_line, end_line,
                    provider, model, dimensions, embedding
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        repository_id,
                        path,
                        object_id,
                        start_line,
                        end_line,
                        settings.embedding_provider,
                        settings.embedding_model,
                        len(vector),
                        json.dumps(vector),
                    )
                    for path, object_id, start_line, end_line, vector in pending
                ],
            )

    return EmbeddingSummary(
        repository_id=repository_id,
        indexed_chunks=indexed,
        skipped_chunks=skipped,
        provider=settings.embedding_provider,
        model=settings.embedding_model,
        dimensions=dimensions,
        duration_ms=round((perf_counter() - started_at) * 1000, 3),
        more_chunks_available=more_chunks_available,
    )


def list_embeddings(
    repository_id: str,
    provider: str | None = None,
    model: str | None = None,
) -> list[dict[str, object]]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT repository_id, path, object_id, start_line, end_line,
                   provider, model, dimensions, embedding
            FROM repository_embeddings
            WHERE repository_id = ?
              AND (? IS NULL OR provider = ?)
              AND (? IS NULL OR model = ?)
            """,
            (repository_id, provider, provider, model, model),
        ).fetchall()
    return [dict(row) for row in rows]


def score_embeddings(
    repository_id: str,
    embeddings: list[dict[str, object]],
    current_revisions: dict[str, str],
    query_vector: list[float],
) -> list[tuple[float, dict[str, object]]]:
    """Score embeddings against a query, using NumPy when available.

    The matrix is cached per repository/revision set. This keeps the pure-Python
    fallback available but avoids O(chunks * dimensions) Python loops for the
    fully indexed repositories.
    """
    filtered = [
        row for row in embeddings
        if current_revisions.get(str(row["path"])) == str(row["object_id"])
    ]
    if not filtered:
        return []

    try:
        import numpy as np
    except ImportError:
        np = None

    if np is not None:
        key = (
            repository_id,
            len(filtered),
            tuple(sorted(current_revisions.items())),
        )
        cached = _EMBEDDING_SCORE_CACHE.get(key)
        if cached is None:
            try:
                matrix = np.asarray(
                    [json.loads(str(row["embedding"])) for row in filtered],
                    dtype=np.float32,
                )
                query = np.asarray(query_vector, dtype=np.float32)
                if matrix.ndim != 2 or matrix.shape[1] != query.shape[0]:
                    raise ValueError("embedding dimension mismatch")
                norms = np.linalg.norm(matrix, axis=1)
                query_norm = float(np.linalg.norm(query))
                if np.any(norms == 0) or query_norm == 0:
                    raise ValueError("zero embedding norm")
                cached = (filtered, matrix, norms)
                _EMBEDDING_SCORE_CACHE[key] = cached
                while len(_EMBEDDING_SCORE_CACHE) > _EMBEDDING_SCORE_CACHE_LIMIT:
                    _EMBEDDING_SCORE_CACHE.pop(next(iter(_EMBEDDING_SCORE_CACHE)))
            except Exception:
                cached = None
        if cached is not None:
            rows, matrix, norms = cached
            query = np.asarray(query_vector, dtype=np.float32)
            scores = (matrix @ query) / (norms * float(np.linalg.norm(query)))
            return sorted(
                (
                    (float(scores[index]), rows[index])
                    for index in range(len(rows))
                ),
                key=lambda item: (
                    -item[0],
                    str(item[1].get("path", "")).casefold(),
                    int(item[1].get("start_line", 1)),
                ),
            )

    scored: list[tuple[float, dict[str, object]]] = []
    for row in filtered:
        vector = json.loads(str(row["embedding"]))
        scored.append((cosine_similarity(query_vector, vector), row))
    scored.sort(
        key=lambda item: (
            -item[0],
            str(item[1].get("path", "")).casefold(),
            int(item[1].get("start_line", 1)),
        )
    )
    return scored


_EMBEDDING_SCORE_CACHE: dict[tuple, tuple[list[dict[str, object]], object, object]] = {}
_EMBEDDING_SCORE_CACHE_LIMIT = 2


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
        max(limit * 3, 24),
        include_snippets=False,
    )

    embeddings = list_embeddings(
        repository_id,
        settings.embedding_provider,
        settings.embedding_model,
    )
    current_revisions = {file.path: file.object_id for file in files}
    mode = "lexical"
    semantic: list[tuple[float, dict[str, object]]] = []
    if embeddings and embedding_available():
        mode = "hybrid"
        query_vector = generate_embedding(query)
        qdrant_results = search_qdrant(
            query_vector,
            limit * 2,
            repository_id,
            settings.embedding_provider,
            settings.embedding_model,
        )
        for result in qdrant_results:
            payload = result.get("payload")
            if (
                isinstance(payload, dict)
                and current_revisions.get(str(payload.get("path")))
                == payload.get("object_id")
            ):
                semantic.append((float(result.get("score", 0.0)), payload))

        if not any(score > 0 for score, _ in semantic):
            semantic = score_embeddings(
                repository_id, embeddings, current_revisions, query_vector
            )
        semantic.sort(
            key=lambda item: (
                -item[0],
                str(item[1].get("path", "")).casefold(),
                int(item[1].get("start_line", 1)),
            )
        )

    ranked = _fuse_rankings(
        lexical,
        semantic,
        current_revisions,
        query,
        limit,
    )
    file_lookup = {file.path: file for file in files}
    query_terms = set(tokenize(query))
    citations: list[Citation] = []

    for candidate in ranked:
        path = str(candidate["path"])
        file = file_lookup.get(path)
        if file is None:
            continue
        start_line = max(1, int(candidate["start_line"]))
        end_line = max(start_line, int(candidate["end_line"]))
        snippet = str(candidate["snippet"])
        if not snippet:
            try:
                content = read_file_content(repository_path, file)
                lines = content.content.splitlines()
                if candidate["source"] == "lexical":
                    start_line, snippet = find_snippet(
                        content.content,
                        query_terms,
                    )
                    end_line = min(
                        len(lines),
                        start_line + len(snippet.splitlines()) - 1,
                    )
                else:
                    start = min(len(lines), start_line - 1)
                    end = min(len(lines), end_line)
                    snippet = "\n".join(lines[start:end])
            except (
                ValueError,
                subprocess.TimeoutExpired,
                subprocess.CalledProcessError,
            ):
                pass
        citations.append(Citation(
            repository_id=repository_id,
            path=path,
            object_id=str(candidate["object_id"]),
            language=file.language,
            start_line=start_line,
            end_line=end_line,
            snippet=snippet,
        ))

    return mode, citations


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
