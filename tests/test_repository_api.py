"""Repository API integration tests."""

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.api import repositories as repository_api
from app.models.repository import RepositoryMetadata

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_repositories():
    repository_api.repositories.clear()
    yield
    repository_api.repositories.clear()


def test_empty_repository_list():
    response = client.get("/repositories")

    assert response.status_code == 200
    assert response.json() == []


def test_invalid_repository_import():
    response = client.post(
        "/repositories/import",
        json={"url": "https://google.com"},
    )

    assert response.status_code == 400


def test_repository_not_found():
    response = client.get("/repositories/nonexistent")

    assert response.status_code == 404


def test_successful_repository_import(monkeypatch):
    metadata = RepositoryMetadata(
        id="test-repository",
        name="example",
        owner="developer",
        url="https://github.com/developer/example",
        branch="main",
        total_files=10,
        languages={"Python": 8, "HTML": 2},
        status="imported",
    )

    monkeypatch.setattr(
        repository_api,
        "import_repository",
        lambda url: metadata,
    )

    response = client.post(
        "/repositories/import",
        json={"url": metadata.url},
    )

    assert response.status_code == 201
    assert response.json()["total_files"] == 10
    assert response.json()["status"] == "imported"

    listing = client.get("/repositories")
    assert listing.status_code == 200
    assert len(listing.json()) == 1

    detail = client.get("/repositories/test-repository")
    assert detail.status_code == 200
    assert detail.json()["name"] == "example"


def test_missing_repository_url():
    response = client.post(
        "/repositories/import",
        json={},
    )

    assert response.status_code == 422
