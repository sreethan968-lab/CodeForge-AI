"""Integration tests for the read-only repository file API."""

import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient

from app.api import repository_files
from app.core import database
from app.main import app
from app.models.ai import Citation
from app.models.repository import RepositoryMetadata
from app.services.file_indexer import MAX_FILE_SIZE, index_repository
from app.services.file_storage import save_files
from app.services.repository_storage import save_repository


client = TestClient(app)


@pytest.fixture
def indexed_repository(tmp_path, monkeypatch):
    monkeypatch.setattr(
        database,
        "DATABASE_PATH",
        tmp_path / "test.db",
    )
    database.initialize_database()

    repository_id = "a" * 32
    worktree = tmp_path / "worktree"
    worktree.mkdir()

    def git(*args):
        subprocess.run(
            ["git", *args],
            cwd=worktree,
            check=True,
            capture_output=True,
        )

    git("init")
    git("config", "user.name", "CodeForge Test")
    git("config", "user.email", "test@example.com")

    source_directory = worktree / "src"
    source_directory.mkdir()
    (source_directory / "main.py").write_text(
        "print('safe preview')\n",
        encoding="utf-8",
    )
    (worktree / "image.png").write_bytes(b"\x89PNG\x00")
    (worktree / "large.txt").write_bytes(
        b"x" * (MAX_FILE_SIZE + 1)
    )

    git("add", ".")
    git("commit", "-m", "Add indexed files")

    workspace = tmp_path / "repositories"
    workspace.mkdir()
    repository_path = workspace / repository_id
    shutil.copytree(worktree / ".git", repository_path)
    monkeypatch.setattr(
        repository_files,
        "WORKSPACE",
        workspace,
    )

    save_repository(
        RepositoryMetadata(
            id=repository_id,
            name="sample",
            owner="developer",
            url="https://github.com/developer/sample",
            branch="main",
            total_files=3,
        )
    )
    files = index_repository(repository_id, repository_path)
    save_files(repository_id, files)

    return repository_id


def test_list_repository_files(indexed_repository):
    response = client.get(
        f"/repositories/{indexed_repository}/files"
    )

    assert response.status_code == 200
    files = {item["path"]: item for item in response.json()}
    assert set(files) == {"image.png", "large.txt", "src/main.py"}
    assert files["src/main.py"]["is_readable"] is True
    assert files["image.png"]["is_readable"] is False
    assert files["large.txt"]["is_readable"] is False


def test_retrieve_source_through_api(indexed_repository):
    response = client.get(
        f"/repositories/{indexed_repository}/content",
        params={"path": "src/main.py"},
    )

    assert response.status_code == 200
    assert response.json()["content"] == "print('safe preview')\n"
    assert response.json()["path"] == "src/main.py"


@pytest.mark.parametrize("path", ["image.png", "large.txt"])
def test_reject_unpreviewable_content(indexed_repository, path):
    response = client.get(
        f"/repositories/{indexed_repository}/content",
        params={"path": path},
    )

    assert response.status_code == 400


def test_content_endpoint_only_returns_indexed_paths(indexed_repository):
    response = client.get(
        f"/repositories/{indexed_repository}/content",
        params={"path": "../../outside.txt"},
    )

    assert response.status_code == 404


def test_semantic_search_endpoint_returns_grounded_citations(
    indexed_repository,
    monkeypatch,
):
    monkeypatch.setattr(
        repository_files,
        "retrieve_hybrid",
        lambda *_: (
            "hybrid",
            [
                Citation(
                    repository_id=indexed_repository,
                    path="src/main.py",
                    object_id="c" * 40,
                    language="Python",
                    start_line=1,
                    end_line=1,
                    snippet="print('safe preview')",
                )
            ],
        ),
    )

    response = client.post(
        f"/repositories/{indexed_repository}/semantic-search",
        json={"message": "safe preview"},
    )

    assert response.status_code == 200
    body = response.json()
    assert body["retrieval_mode"] == "hybrid"
    assert body["citations"][0]["path"] == "src/main.py"
    assert body["citations"][0]["start_line"] == 1
