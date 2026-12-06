"""SQLite repository persistence tests."""

import pytest

from app.core import database
from app.models.repository import RepositoryMetadata
from app.services import repository_storage


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    monkeypatch.setattr(
        database,
        "DATABASE_PATH",
        tmp_path / "test.db",
    )
    database.initialize_database()


def sample_repository():
    return RepositoryMetadata(
        id="test-repo-001",
        name="CodeForge-AI",
        owner="developer",
        url="https://github.com/developer/CodeForge-AI",
        branch="main",
        total_files=52,
        languages={
            "Python": 10,
            "TypeScript": 21,
        },
    )


def test_repository_persistence():
    repository = sample_repository()

    repository_storage.save_repository(repository)

    database.initialize_database()

    stored = repository_storage.get_repository(
        repository.id
    )

    assert stored is not None
    assert stored == repository

    assert len(
        repository_storage.list_repositories()
    ) == 1


def test_repository_update():
    repository = sample_repository()

    repository_storage.save_repository(repository)

    repository.total_files = 75

    repository_storage.save_repository(repository)

    stored = repository_storage.get_repository(
        repository.id
    )

    assert stored.total_files == 75
    assert len(
        repository_storage.list_repositories()
    ) == 1


def test_missing_repository():
    assert repository_storage.get_repository(
        "nonexistent"
    ) is None

    assert repository_storage.list_repositories() == []
