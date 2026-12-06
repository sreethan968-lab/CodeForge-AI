"""API and persistence tests for repository code structure."""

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
from app.services.file_storage import list_files, save_files
from app.services.repository_storage import save_repository


client = TestClient(app)
REPOSITORY_ID = "d" * 32


@pytest.fixture
def indexed_repository(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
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

    (working_copy / "main.py").write_text(
        "import os\n"
        "class Engine:\n"
        "    def start(self) -> None:\n"
        "        def nested():\n"
        "            return os.name\n"
        "        nested()\n"
        "def make_engine():\n"
        "    return Engine()\n",
        encoding="utf-8",
    )
    (working_copy / "broken.py").write_text(
        "def broken(:\n    pass\n",
        encoding="utf-8",
    )
    (working_copy / "README.md").write_text(
        "# Documentation\n",
        encoding="utf-8",
    )
    git("add", ".")
    git("commit", "-m", "Add parser fixtures")

    workspace = tmp_path / "repositories"
    workspace.mkdir()
    repository_path = workspace / REPOSITORY_ID
    shutil.copytree(working_copy / ".git", repository_path)
    monkeypatch.setattr(repository_files, "WORKSPACE", workspace)

    save_repository(
        RepositoryMetadata(
            id=REPOSITORY_ID,
            name="parser-fixture",
            owner="developer",
            url="https://github.com/developer/parser-fixture",
            branch="main",
            total_files=3,
            languages={"Python": 2, "Markdown": 1},
        )
    )
    files = index_repository(REPOSITORY_ID, repository_path)
    save_files(REPOSITORY_ID, files)

    return repository_path


def test_targeted_file_structure_index_is_persistent(
    indexed_repository: Path,
) -> None:
    initial = client.get(
        f"/repositories/{REPOSITORY_ID}/structure",
        params={"path": "main.py"},
    )
    assert initial.status_code == 200
    assert initial.json()["status"] == "not_indexed"

    indexed = client.post(
        f"/repositories/{REPOSITORY_ID}/structure/index",
        params={"path": "main.py"},
    )
    assert indexed.status_code == 200
    assert indexed.json()["status"] == "parsed"
    assert {symbol["kind"] for symbol in indexed.json()["symbols"]} == {
        "import",
        "class",
        "method",
        "function",
    }

    persisted = client.get(
        f"/repositories/{REPOSITORY_ID}/structure",
        params={"path": "main.py"},
    )
    assert persisted.json() == indexed.json()

    save_files(REPOSITORY_ID, list_files(REPOSITORY_ID))
    after_file_reindex = client.get(
        f"/repositories/{REPOSITORY_ID}/structure",
        params={"path": "main.py"},
    )
    assert after_file_reindex.json()["status"] == "not_indexed"


def test_repository_index_reports_parse_and_support_states(
    indexed_repository: Path,
) -> None:
    response = client.post(
        f"/repositories/{REPOSITORY_ID}/structure/index"
    )

    assert response.status_code == 200
    assert response.json() == {
        "repository_id": REPOSITORY_ID,
        "indexed_files": 3,
        "parsed_files": 1,
        "error_files": 1,
        "unsupported_files": 1,
        "skipped_files": 0,
    }

    malformed = client.get(
        f"/repositories/{REPOSITORY_ID}/structure",
        params={"path": "broken.py"},
    )
    assert malformed.json()["status"] == "error"
    assert malformed.json()["error"]

    unsupported = client.get(
        f"/repositories/{REPOSITORY_ID}/structure",
        params={"path": "README.md"},
    )
    assert unsupported.json()["status"] == "unsupported"
    assert unsupported.json()["can_index"] is False


def test_structure_api_requires_an_indexed_file(
    indexed_repository: Path,
) -> None:
    response = client.post(
        f"/repositories/{REPOSITORY_ID}/structure/index",
        params={"path": "../outside.py"},
    )

    assert response.status_code == 404
