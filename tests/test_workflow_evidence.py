"""Workflow drafts receive expanded, revision-specific source evidence."""

from pathlib import Path

from app.models.repository_file import FileContent, RepositoryFile
from app.models.search import SearchResult
from app.agents import workflow_graph


def test_draft_evidence_expands_matches_and_deduplicates_paths(
    monkeypatch,
) -> None:
    repository_id = "a" * 32
    file = RepositoryFile(
        repository_id=repository_id,
        path="src/main.py",
        name="main.py",
        extension=".py",
        language="Python",
        size_bytes=100,
        object_id="b" * 40,
        is_binary=False,
        is_readable=True,
    )
    results = [
        SearchResult(
            repository_id=repository_id,
            path=file.path,
            object_id=file.object_id,
            language=file.language,
            score=1.0,
            start_line=10,
            snippet="matched line",
        ),
        SearchResult(
            repository_id=repository_id,
            path=file.path,
            object_id=file.object_id,
            language=file.language,
            score=0.9,
            start_line=12,
            snippet="another match",
        ),
    ]
    source = "\n".join(f"line {number}" for number in range(1, 31))
    monkeypatch.setattr(workflow_graph, "search_repository", lambda *args: results)
    monkeypatch.setattr(
        workflow_graph,
        "read_file_content",
        lambda *_: FileContent(
            path=file.path,
            language=file.language,
            size_bytes=len(source),
            content=source,
            line_count=30,
        ),
    )

    state = workflow_graph.retrieve_draft_evidence({
        "repository_id": repository_id,
        "repository_path": Path("."),
        "indexed_files": [file],
        "kind": "test",
        "query": "main",
    })

    assert len(state["evidence"]) == 1
    assert state["evidence"][0].start_line == 4
    assert state["evidence"][0].end_line == 27
    assert "line 10" in state["evidence"][0].snippet
