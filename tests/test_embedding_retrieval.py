"""Hybrid retrieval stays repository- and revision-scoped."""

from pathlib import Path

import pytest

from app.models.repository_file import RepositoryFile
from app.models.search import SearchResult
from app.services import embedding_indexer
from evaluation.run_retrieval import score_paths


def test_stale_qdrant_hit_falls_back_to_current_sqlite_embedding(
    monkeypatch,
) -> None:
    current_file = RepositoryFile(
        repository_id="a" * 32,
        path="src/main.py",
        name="main.py",
        extension=".py",
        language="Python",
        size_bytes=20,
        object_id="current-revision",
        is_binary=False,
        is_readable=True,
    )
    monkeypatch.setattr(
        embedding_indexer,
        "search_repository",
        lambda *args, **kwargs: [],
    )
    monkeypatch.setattr(embedding_indexer, "embedding_available", lambda: True)
    monkeypatch.setattr(embedding_indexer, "generate_embedding", lambda _: [1.0, 0.0])
    monkeypatch.setattr(embedding_indexer, "qdrant_available", lambda: True)
    monkeypatch.setattr(
        embedding_indexer,
        "search_qdrant",
        lambda *args: [{
            "score": 1.0,
            "payload": {
                "path": "src/main.py",
                "object_id": "stale-revision",
                "start_line": 1,
                "end_line": 1,
                "snippet": "old code",
            },
        }],
    )
    monkeypatch.setattr(
        embedding_indexer,
        "list_embeddings",
        lambda *args: [{
            "path": "src/main.py",
            "object_id": "current-revision",
            "start_line": 1,
            "end_line": 1,
            "embedding": "[1.0, 0.0]",
            "snippet": "current code",
        }],
    )
    monkeypatch.setattr(
        embedding_indexer,
        "read_file_content",
        lambda *_: type("Content", (), {"content": "current code"})(),
    )

    mode, citations = embedding_indexer.retrieve_hybrid(
        "a" * 32,
        Path("."),
        [current_file],
        "find current code",
    )

    assert mode == "hybrid"
    assert len(citations) == 1
    assert citations[0].object_id == "current-revision"
    assert citations[0].snippet == "current code"


def test_embedding_chunks_are_bounded_by_configured_char_limit(
    monkeypatch,
) -> None:
    from app.core.config import settings

    original = settings.max_embedding_chars
    object.__setattr__(settings, "max_embedding_chars", 8)
    try:
        chunks = embedding_indexer.chunk_content("x" * 100)
        assert len(chunks) == 1
        assert len(chunks[0][2]) == 8
    finally:
        object.__setattr__(settings, "max_embedding_chars", original)


def _file(repository_id: str, path: str) -> RepositoryFile:
    return RepositoryFile(
        repository_id=repository_id,
        path=path,
        name=Path(path).name,
        extension=Path(path).suffix,
        language="Markdown" if path.endswith(".md") else "Python",
        size_bytes=128,
        object_id=f"revision:{path}",
        is_binary=False,
        is_readable=True,
    )


def _search_result(file: RepositoryFile, score: float) -> SearchResult:
    return SearchResult(
        repository_id=file.repository_id,
        path=file.path,
        object_id=file.object_id,
        language=file.language,
        score=score,
        start_line=1,
        snippet="",
    )


def _embedding(file: RepositoryFile, vector: list[float]) -> dict[str, object]:
    return {
        "path": file.path,
        "object_id": file.object_id,
        "start_line": 1,
        "end_line": 1,
        "embedding": str(vector),
    }


def _configure_retrieval_mocks(
    monkeypatch: pytest.MonkeyPatch,
    lexical: list[SearchResult],
    embeddings: list[dict[str, object]],
) -> None:
    monkeypatch.setattr(
        embedding_indexer,
        "search_repository",
        lambda *args, **kwargs: lexical,
    )
    monkeypatch.setattr(
        embedding_indexer,
        "list_embeddings",
        lambda *args: embeddings,
    )
    monkeypatch.setattr(embedding_indexer, "embedding_available", lambda: True)
    monkeypatch.setattr(embedding_indexer, "generate_embedding", lambda _: [1.0, 0.0])
    monkeypatch.setattr(embedding_indexer, "qdrant_available", lambda: False)
    monkeypatch.setattr(
        embedding_indexer,
        "read_file_content",
        lambda _, file: type(
            "Content",
            (),
            {"content": f"{file.path}\nimplementation evidence"},
        )(),
    )


def test_implementation_query_ranks_source_files_over_progress_docs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository_id = "b" * 32
    expected = {
        "app/services/embedding_indexer.py",
        "app/services/ai_provider.py",
        "app/agents/rag_graph.py",
    }
    files = [
        _file(repository_id, "docs/PROJECT_PROGRESS.md"),
        _file(repository_id, "docs/ARCHITECTURE.md"),
        _file(repository_id, "docs/ROADMAP.md"),
        _file(repository_id, "README.md"),
        *[_file(repository_id, path) for path in sorted(expected)],
    ]
    lexical = [
        _search_result(file, float(len(files) - rank))
        for rank, file in enumerate(files, start=1)
    ]
    embeddings = [
        _embedding(
            file,
            [1.0, 0.0]
            if file.path.startswith(("docs/", "README"))
            else [0.2, 0.98],
        )
        for file in files
    ]
    _configure_retrieval_mocks(monkeypatch, lexical, embeddings)

    mode, citations = embedding_indexer.retrieve_hybrid(
        repository_id,
        Path("."),
        files,
        "How are code embeddings generated and stored?",
        limit=3,
    )

    paths = [citation.path for citation in citations]
    assert mode == "hybrid"
    assert set(paths) == expected
    recall, mrr = score_paths(paths, expected)
    assert recall == 1.0
    assert mrr == 1.0


def test_documentation_query_keeps_architecture_docs_ranked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository_id = "c" * 32
    expected = {
        "docs/ARCHITECTURE.md",
        "docs/ROADMAP.md",
        "README.md",
    }
    files = [
        _file(repository_id, "app/agents/__init__.py"),
        _file(repository_id, "docs/ARCHITECTURE.md"),
        _file(repository_id, "docs/ROADMAP.md"),
        _file(repository_id, "README.md"),
        _file(repository_id, "docs/PROJECT_PROGRESS.md"),
    ]
    lexical = [
        _search_result(file, float(len(files) - rank))
        for rank, file in enumerate(files, start=1)
    ]
    embeddings = [
        _embedding(
            file,
            [0.2, 0.98]
            if file.path == "docs/PROJECT_PROGRESS.md"
            else [1.0, 0.0]
            if file.path.startswith("app/")
            else [0.9, 0.1],
        )
        for file in files
    ]
    _configure_retrieval_mocks(monkeypatch, lexical, embeddings)

    mode, citations = embedding_indexer.retrieve_hybrid(
        repository_id,
        Path("."),
        files,
        "Where is the system architecture documented?",
        limit=3,
    )

    paths = [citation.path for citation in citations]
    assert mode == "hybrid"
    assert len(paths) == len(set(paths))
    assert paths[0] == "docs/ARCHITECTURE.md"
    recall, mrr = score_paths(paths, expected)
    assert recall == 1.0
    assert mrr == 1.0
