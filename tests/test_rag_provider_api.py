"""API regression tests for explicit RAG provider errors."""

import pytest
from fastapi.testclient import TestClient

from app.agents import rag_graph
from app.api import repository_files
from app.core import database
from app.main import app
from app.models.repository import RepositoryMetadata
from app.services.repository_storage import save_repository

client = TestClient(app)
REPOSITORY_ID = "f" * 32


@pytest.fixture
def rag_api_client(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "test.db")
    database.initialize_database()

    workspace = tmp_path / "repositories"
    workspace.mkdir()
    (workspace / REPOSITORY_ID).mkdir()
    monkeypatch.setattr(repository_files, "WORKSPACE", workspace)
    save_repository(
        RepositoryMetadata(
            id=REPOSITORY_ID,
            name="provider-api-fixture",
            owner="developer",
            url="https://github.com/developer/provider-api-fixture",
            branch="main",
            total_files=0,
            languages={},
        )
    )
    return client


def test_invalid_provider_returns_422(rag_api_client):
    response = rag_api_client.post(
        f"/api/repositories/{REPOSITORY_ID}/rag/query",
        json={"message": "Where is foo?", "provider": "bogus"},
    )

    assert response.status_code == 422
    assert "Invalid LLM provider" in response.json()["detail"]


def test_unavailable_explicit_provider_returns_409(rag_api_client, monkeypatch):
    monkeypatch.setattr(rag_graph, "llm_provider_available", lambda provider: False)

    response = rag_api_client.post(
        f"/api/repositories/{REPOSITORY_ID}/rag/query",
        json={"message": "Where is foo?", "provider": "ollama"},
    )

    assert response.status_code == 409
    assert "Refusing to fall back" in response.json()["detail"]