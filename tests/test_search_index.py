"""Tests for local repository code search."""

import shutil
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api import repository_files
from app.core import database
from app.main import app
from app.models.repository import RepositoryMetadata
from app.services.file_indexer import index_repository
from app.services.file_storage import save_files
from app.services.repository_storage import save_repository
from app.services.search_indexer import (
    index_repository_search,
    search_repository,
    tokenize,
)


client = TestClient(app)
REPOSITORY_ID = "e" * 32


@pytest.fixture
def search_repository_fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "test.db")
    database.initialize_database()

    working_copy = tmp_path / "worktree"
    working_copy.mkdir()

    def git(*args: str) -> None:
        subprocess.run(
            ["git", *args],
            cwd=working_copy,
            check=True,
            capture_output=True,
        )

    git("init")
    git("config", "user.name", "CodeForge Test")
    git("config", "user.email", "test@example.com")

    (working_copy / "engine.py").write_text(
        "class SearchEngine:\n"
        "    def findRelevantDocument(self, query: str):\n"
        "        normalized_query = query.strip()\n"
        "        return normalized_query\n",
        encoding="utf-8",
    )
    (working_copy / "README.md").write_text(
        "# Search documentation\n",
        encoding="utf-8",
    )
    git("add", ".")
    git("commit", "-m", "Add search fixtures")

    workspace = tmp_path / "repositories"
    workspace.mkdir()
    repository_path = workspace / REPOSITORY_ID
    shutil.copytree(working_copy / ".git", repository_path)
    monkeypatch.setattr(repository_files, "WORKSPACE", workspace)

    save_repository(
        RepositoryMetadata(
            id=REPOSITORY_ID,
            name="search-fixture",
            owner="developer",
            url="https://github.com/developer/search-fixture",
            branch="main",
            total_files=2,
            languages={"Python": 1, "Markdown": 1},
        )
    )
    files = index_repository(REPOSITORY_ID, repository_path)
    save_files(REPOSITORY_ID, files)

    return repository_path, files


def test_tokenizer_expands_camel_case_and_snake_case() -> None:
    assert "find" in tokenize("findRelevant_document")
    assert "relevant" in tokenize("findRelevant_document")
    assert "document" in tokenize("findRelevant_document")
    assert tokenize(
        "embeddings generated stored indexing retrieval ranking"
    ) == [
        "embedding",
        "generate",
        "store",
        "index",
        "search",
        "rank",
    ]


def test_search_index_endpoint_indexes_readable_files(
    search_repository_fixture,
) -> None:
    response = client.post(
        f"/repositories/{REPOSITORY_ID}/search/index"
    )

    assert response.status_code == 200
    assert response.json()["repository_id"] == REPOSITORY_ID
    assert response.json()["indexed_files"] == 2


def test_search_returns_ranked_matching_snippet(
    search_repository_fixture,
) -> None:
    repository_path, files = search_repository_fixture
    index_repository_search(REPOSITORY_ID, repository_path, files)

    results = search_repository(
        REPOSITORY_ID,
        repository_path,
        files,
        "find relevant",
        20,
    )

    assert results
    assert results[0].path == "engine.py"
    assert "findRelevantDocument" in results[0].snippet
    assert results[0].start_line >= 1


def test_search_candidates_can_skip_snippet_file_reads(
    search_repository_fixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import app.services.search_indexer as search_indexer

    repository_path, files = search_repository_fixture
    index_repository_search(REPOSITORY_ID, repository_path, files)

    def fail_read(*args: object, **kwargs: object) -> None:
        raise AssertionError("candidate ranking must not read file contents")

    monkeypatch.setattr(search_indexer, "read_file_content", fail_read)
    results = search_repository(
        REPOSITORY_ID,
        repository_path,
        files,
        "find relevant",
        8,
        include_snippets=False,
    )

    assert results
    assert results[0].path == "engine.py"
    assert all(not result.snippet for result in results)


def test_search_filters_documents_from_an_old_revision(
    search_repository_fixture,
) -> None:
    repository_path, files = search_repository_fixture
    index_repository_search(REPOSITORY_ID, repository_path, files)

    stale_files = [
        file.model_copy(update={"object_id": "f" * 40})
        if file.path == "engine.py"
        else file
        for file in files
    ]
    results = search_repository(
        REPOSITORY_ID,
        repository_path,
        stale_files,
        "SearchEngine",
        20,
    )

    assert all(result.path != "engine.py" for result in results)


def test_assistant_returns_grounded_search_evidence(
    search_repository_fixture,
) -> None:
    repository_path, files = search_repository_fixture
    index_response = client.post(
        f"/repositories/{REPOSITORY_ID}/search/index"
    )
    assert index_response.status_code == 200

    response = client.post(
        f"/repositories/{REPOSITORY_ID}/assistant/query",
        json={"message": "findRelevantDocument"},
    )

    assert response.status_code == 200
    body = response.json()
    assert "evidence" in body["answer"] or body["evidence"]
    assert body["evidence"][0]["path"] == "engine.py"


def test_assistant_rejects_short_messages(
    search_repository_fixture,
) -> None:
    response = client.post(
        f"/repositories/{REPOSITORY_ID}/assistant/query",
        json={"message": "x"},
    )
    assert response.status_code == 422


@pytest.mark.parametrize("kind", ["debug", "refactor", "test"])
def test_workflow_plan_endpoint_returns_evidence(
    search_repository_fixture,
    kind: str,
) -> None:
    client.post(f"/repositories/{REPOSITORY_ID}/search/index")
    response = client.post(
        f"/repositories/{REPOSITORY_ID}/workflow/plan",
        json={"kind": kind, "query": "SearchEngine"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["kind"] == kind
    assert len(body["steps"]) == 3
    assert body["evidence"]


def test_workflow_run_requires_explicit_decision(
    search_repository_fixture,
) -> None:
    created = client.post(
        f"/repositories/{REPOSITORY_ID}/workflow/runs",
        json={"kind": "test", "summary": "Add focused search tests."},
    )
    assert created.status_code == 200
    run = created.json()
    assert run["status"] == "pending_approval"

    approved = client.post(
        f"/repositories/{REPOSITORY_ID}/workflow/runs/{run['run_id']}/decision",
        json={"decision": "approve"},
    )
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"

    second_decision = client.post(
        f"/repositories/{REPOSITORY_ID}/workflow/runs/{run['run_id']}/decision",
        json={"decision": "reject"},
    )
    assert second_decision.status_code == 200
    assert second_decision.json()["status"] == "approved"


def test_evaluation_summary_reports_local_index_coverage(
    search_repository_fixture,
) -> None:
    client.post(f"/repositories/{REPOSITORY_ID}/search/index")
    response = client.get("/evaluation/summary")

    assert response.status_code == 200
    body = response.json()
    assert body["repositories"] >= 1
    assert body["indexed_files"] >= 2
    assert body["readable_files"] >= 2
    assert body["search_documents"] >= 2


def test_langgraph_rag_query_returns_grounded_state(
    search_repository_fixture,
) -> None:
    from app.agents.rag_graph import run_rag_graph

    repository_path, files = search_repository_fixture
    client.post(f"/repositories/{REPOSITORY_ID}/search/index")

    response = run_rag_graph(
        REPOSITORY_ID,
        repository_path,
        files,
        "SearchEngine",
    )

    assert response.repository_id == REPOSITORY_ID
    assert response.retrieval_mode in {"hybrid", "lexical", "none"}


@pytest.mark.parametrize("kind", ["debug", "refactor", "test"])
def test_langgraph_workflow_drafts_are_review_only(
    search_repository_fixture,
    kind: str,
) -> None:
    import app.agents.workflow_graph as workflow_graph

    client.post(f"/repositories/{REPOSITORY_ID}/search/index")

    original = workflow_graph.llm_available
    workflow_graph.llm_available = lambda: False
    try:
        response = client.post(
            f"/repositories/{REPOSITORY_ID}/workflow/draft",
            json={"kind": kind, "query": "SearchEngine"},
        )
    finally:
        workflow_graph.llm_available = original

    assert response.status_code == 200
    body = response.json()
    assert body["kind"] == kind
    assert "No LLM is available" in body["draft"]


def test_provider_status_does_not_claim_fake_availability(
) -> None:
    response = client.get("/providers/status")
    assert response.status_code == 200
    body = response.json()
    assert body["llm_provider"] in {"none", "ollama", "openai", "openai_compatible"}
    assert isinstance(body["llm_available"], bool)
    assert isinstance(body["embedding_available"], bool)
    assert isinstance(body["qdrant_configured"], bool)


def test_embedding_index_requires_a_configured_provider(
    search_repository_fixture,
) -> None:
    import app.services.embedding_indexer as embedding_indexer

    original = embedding_indexer.embedding_available
    embedding_indexer.embedding_available = lambda: False
    try:
        response = client.post(
            f"/repositories/{REPOSITORY_ID}/embeddings/index"
        )
    finally:
        embedding_indexer.embedding_available = original

    assert response.status_code in {409, 502}


def test_rag_query_returns_citations_without_a_provider(
    search_repository_fixture,
) -> None:
    client.post(f"/repositories/{REPOSITORY_ID}/search/index")
    response = client.post(
        f"/repositories/{REPOSITORY_ID}/rag/query",
        json={"message": "SearchEngine"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["retrieval_mode"] in {"lexical", "hybrid", "none"}
    assert "No repository evidence" in body["answer"] or body["citations"]
