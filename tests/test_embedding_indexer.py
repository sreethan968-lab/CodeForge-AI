"""Tests for vectorized embedding scoring and its pure-Python fallback."""

import builtins
import json
import math

import pytest

from app.services.ai_provider import cosine_similarity
from app.services.embedding_indexer import score_embeddings


def _row(path: str, object_id: str, start_line: int, vector: list[float]) -> dict:
    return {
        "path": path,
        "object_id": object_id,
        "start_line": start_line,
        "end_line": start_line + 2,
        "embedding": json.dumps(vector),
    }


def _expected(rows, query):
    scored = [
        (cosine_similarity(query, json.loads(row["embedding"])), row)
        for row in rows
    ]
    return sorted(
        scored,
        key=lambda item: (
            -item[0],
            item[1]["path"].casefold(),
            item[1]["start_line"],
        ),
    )


def test_score_embeddings_matches_pure_cosine():
    rows = [
        _row("a.py", "a1", 1, [1.0, 0.0, 0.0]),
        _row("b.py", "b1", 1, [0.0, 1.0, 0.0]),
        _row("c.py", "c1", 1, [0.6, 0.8, 0.0]),
        _row("d.py", "d1", 1, [1.0, 1.0, 0.0]),
    ]
    current = {row["path"]: row["object_id"] for row in rows}
    query = [0.0, 1.0, 0.0]

    scored = score_embeddings("repo-vector-test", rows, current, query)
    expected = _expected(rows, query)

    assert [row["path"] for _, row in scored] == [row["path"] for _, row in expected]
    for (score, row), (expected_score, expected_row) in zip(scored, expected):
        assert row["path"] == expected_row["path"]
        assert score == pytest.approx(expected_score, abs=1e-5)


def test_score_embeddings_filters_stale_revisions():
    rows = [
        _row("a.py", "a1", 1, [1.0, 0.0, 0.0]),
        _row("b.py", "b1", 1, [0.0, 1.0, 0.0]),
    ]
    current = {row["path"]: row["object_id"] for row in rows}
    current["a.py"] = "stale"

    scored = score_embeddings("repo-vector-stale", rows, current, [0.0, 1.0, 0.0])

    assert [row["path"] for _, row in scored] == ["b.py"]


def test_score_embeddings_pure_fallback(monkeypatch):
    rows = [
        _row("x.py", "x1", 1, [1.0, 2.0, 3.0]),
        _row("y.py", "y1", 1, [3.0, 2.0, 1.0]),
    ]
    current = {row["path"]: row["object_id"] for row in rows}
    query = [1.0, 0.0, 0.0]
    expected = _expected(rows, query)

    real_import = builtins.__import__

    def blocked_numpy(name, *args, **kwargs):
        if name == "numpy" or name.startswith("numpy."):
            raise ImportError("numpy blocked for test")
        return real_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, "__import__", blocked_numpy)
    scored = score_embeddings("repo-vector-fallback", rows, current, query)

    assert [row["path"] for _, row in scored] == [row["path"] for _, row in expected]
    for (score, row), (expected_score, expected_row) in zip(scored, expected):
        assert row["path"] == expected_row["path"]
        assert score == pytest.approx(expected_score, abs=1e-12)