"""Hybrid retrieval stays repository- and revision-scoped."""

from pathlib import Path

from app.models.repository_file import RepositoryFile
from app.services import embedding_indexer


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
    monkeypatch.setattr(embedding_indexer, "search_repository", lambda *args: [])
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
