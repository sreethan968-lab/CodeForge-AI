"""Repository API integration tests."""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.core import database
from app.api import repositories as repository_api
from app.models.repository import RepositoryMetadata
from app.models.repository_file import RepositoryFile
from app.services import file_storage, repository_storage

client = TestClient(app)


@pytest.fixture(autouse=True)
def reset_repositories(tmp_path, monkeypatch):
    monkeypatch.setattr(
        database,
        "DATABASE_PATH",
        tmp_path / "test.db",
    )
    database.initialize_database()
    yield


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
    indexed_files = [
        RepositoryFile(
            repository_id=metadata.id,
            path="main.py",
            name="main.py",
            extension=".py",
            language="Python",
            size_bytes=10,
            object_id="a" * 40,
        ),
        RepositoryFile(
            repository_id=metadata.id,
            path="index.html",
            name="index.html",
            extension=".html",
            language="HTML",
            size_bytes=10,
            object_id="b" * 40,
        ),
    ]

    monkeypatch.setattr(
        repository_api,
        "import_repository",
        lambda url: metadata,
    )

    monkeypatch.setattr(
        repository_api,
        "index_repository",
        lambda repository_id, path: indexed_files,
    )

    response = client.post(
        "/repositories/import",
        json={"url": metadata.url},
    )

    assert response.status_code == 201
    assert response.json()["total_files"] == 2
    assert response.json()["languages"] == {"Python": 1, "HTML": 1}
    assert response.json()["status"] == "imported"

    listing = client.get("/repositories")
    assert listing.status_code == 200
    assert len(listing.json()) == 1

    detail = client.get("/repositories/test-repository")
    assert detail.status_code == 200
    assert detail.json()["name"] == "example"


def test_duplicate_import_reconciles_metadata_without_cloning(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    repository_id = "b" * 32
    repository = RepositoryMetadata(
        id=repository_id,
        name="example",
        owner="developer",
        url="https://github.com/developer/example",
        branch="main",
        total_files=2,
        languages={"Python": 2},
    )
    repository_storage.save_repository(repository)

    workspace = tmp_path / "repositories"
    repository_path = workspace / repository_id
    repository_path.mkdir(parents=True)
    monkeypatch.setattr(repository_api, "WORKSPACE", workspace)

    indexed_files = [
        RepositoryFile(
            repository_id=repository_id,
            path="main.ts",
            name="main.ts",
            extension=".ts",
            language="TypeScript",
            size_bytes=10,
            object_id="c" * 40,
        )
    ]
    indexed_paths: list[Path] = []
    import_calls: list[str] = []

    def mock_index(
        repository_id: str,
        path: Path,
    ) -> list[RepositoryFile]:
        indexed_paths.append(path)
        return indexed_files

    monkeypatch.setattr(repository_api, "index_repository", mock_index)
    monkeypatch.setattr(
        repository_api,
        "import_repository",
        lambda url: import_calls.append(url),
    )

    response = client.post(
        "/repositories/import",
        json={"url": repository.url},
    )

    assert response.status_code == 200
    assert response.json()["total_files"] == 1
    assert response.json()["languages"] == {"TypeScript": 1}
    assert indexed_paths == [repository_path]
    assert import_calls == []
    assert len(file_storage.list_files(repository_id)) == 1
    stored = repository_storage.get_repository(repository_id)
    assert stored.total_files == 1
    assert stored.languages == {"TypeScript": 1}


def test_missing_repository_url():
    response = client.post(
        "/repositories/import",
        json={},
    )

    assert response.status_code == 422


def test_repository_import_limit_blocks_new_repository() -> None:
    original = repository_api.settings.max_repositories
    object.__setattr__(repository_api.settings, "max_repositories", 0)
    try:
        response = client.post(
            "/repositories/import",
            json={"url": "https://github.com/developer/new-repository"},
        )
        assert response.status_code == 429
        assert "import limit" in response.json()["detail"]
    finally:
        object.__setattr__(
            repository_api.settings,
            "max_repositories",
            original,
        )



@pytest.mark.parametrize(
    "duplicate_url",
    [
        "https://github.com/developer/example",
        "https://github.com/developer/example.git",
        "https://github.com/developer/example/",
        "https://github.com/Developer/Example",
    ],
)
def test_duplicate_repository_import(
    monkeypatch,
    tmp_path,
    duplicate_url,
):
    repository_id = "a" * 32

    metadata = RepositoryMetadata(
        id=repository_id,
        name="example",
        owner="developer",
        url="https://github.com/developer/example",
        branch="main",
        total_files=0,
        languages={},
        status="imported",
    )

    workspace = tmp_path / "repositories"
    workspace.mkdir()

    import_calls = []

    def mock_import(url):
        import_calls.append(url)
        (workspace / repository_id).mkdir()
        return metadata

    monkeypatch.setattr(
        repository_api,
        "WORKSPACE",
        workspace,
    )

    monkeypatch.setattr(
        repository_api,
        "import_repository",
        mock_import,
    )

    monkeypatch.setattr(
        repository_api,
        "index_repository",
        lambda repository_id, path: [],
    )

    first = client.post(
        "/repositories/import",
        json={"url": metadata.url},
    )

    second = client.post(
        "/repositories/import",
        json={"url": duplicate_url},
    )

    assert first.status_code == 201
    assert second.status_code == 200

    assert first.json()["id"] == second.json()["id"]
    assert len(import_calls) == 1

    listing = client.get("/repositories")

    assert listing.status_code == 200
    assert len(listing.json()) == 1
