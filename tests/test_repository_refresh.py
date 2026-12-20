"""Atomic, differential repository refresh tests."""

import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.core import database
from app.models.ai import EmbeddingSummary
from app.models.repository import RepositoryMetadata
from app.api import repository_files
from app.services import graph_service, graph_store
from app.services.file_indexer import index_repository
from app.services.graph_service import build_graph
from app.services.graph_store import graph_revision
from app.services.file_storage import list_files, save_files
from app.services.repository_refresh import (
    _head_commit,
    refresh_repository_snapshot,
)
from app.services.repository_storage import save_repository
from app.services.search_indexer import index_repository_search
from app.services.symbol_indexer import index_repository_structure
from app.services.symbol_storage import get_file_structure
from app.models.graph import GraphNodeType


def _git(cwd: Path, *args: str) -> None:
    subprocess.run(
        ["git", *args],
        cwd=cwd,
        check=True,
        capture_output=True,
    )


@pytest.fixture
def refresh_fixture(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(database, "DATABASE_PATH", tmp_path / "test.db")
    database.initialize_database()

    working = tmp_path / "work"
    working.mkdir()
    _git(working, "init", "-b", "main")
    _git(working, "config", "user.name", "CodeForge test")
    _git(working, "config", "user.email", "test@example.com")
    (working / "stable.py").write_text(
        "def stable():\n    return 'stable'\n",
        encoding="utf-8",
    )
    (working / "changed.py").write_text(
        "def before():\n    return 'before'\n",
        encoding="utf-8",
    )
    (working / "removed.py").write_text(
        "def removed():\n    return True\n",
        encoding="utf-8",
    )
    _git(working, "add", ".")
    _git(working, "commit", "-m", "Initial")

    remote = tmp_path / "remote.git"
    subprocess.run(
        ["git", "clone", "--bare", str(working), str(remote)],
        check=True,
        capture_output=True,
    )
    workspace = tmp_path / "repositories"
    workspace.mkdir()
    repository_path = workspace / ("a" * 32)
    shutil.copytree(remote, repository_path)
    repository_id = repository_path.name

    files = index_repository(repository_id, repository_path)
    repository = RepositoryMetadata(
        id=repository_id,
        name="refresh-test",
        owner="developer",
        url="https://github.com/developer/refresh-test",
        branch="main",
        total_files=len(files),
        languages={"Python": len(files)},
        head_commit=_head_commit(repository_path),
    )
    save_repository(repository)
    save_files(repository_id, files)
    index_repository_structure(repository_id, repository_path, files)
    index_repository_search(repository_id, repository_path, files)

    (working / "changed.py").write_text(
        "def after():\n    return 'updated'\n",
        encoding="utf-8",
    )
    (working / "removed.py").unlink()
    (working / "added.py").write_text(
        "def added():\n    return 'new'\n",
        encoding="utf-8",
    )
    _git(working, "add", "-A")
    _git(working, "commit", "-m", "Update files")
    _git(working, "push", str(remote), "main")

    import app.services.repository_refresh as refresh_service

    def clone_local_snapshot(
        metadata: RepositoryMetadata,
        destination: Path,
    ) -> None:
        subprocess.run(
            ["git", "clone", "--bare", str(remote), str(destination)],
            check=True,
            capture_output=True,
        )

    monkeypatch.setattr(
        refresh_service,
        "_clone_snapshot",
        clone_local_snapshot,
    )
    monkeypatch.setattr(
        refresh_service,
        "get_remote_head",
        lambda metadata: _head_commit(remote),
    )
    monkeypatch.setattr(
        refresh_service,
        "settings",
        SimpleNamespace(
            embedding_provider="none",
            max_repository_size_mb=100,
            import_timeout_seconds=120,
        ),
    )
    return repository, repository_path, remote


def test_refresh_updates_changed_files_and_preserves_unchanged_derived_data(
    refresh_fixture,
) -> None:
    repository, repository_path, _ = refresh_fixture
    old_structure = get_file_structure(repository.id, "stable.py")
    assert old_structure is not None
    old_commit = repository.head_commit

    summary = refresh_repository_snapshot(repository, repository_path)

    paths = {file.path for file in list_files(repository.id)}
    assert paths == {"stable.py", "changed.py", "added.py"}
    assert summary.previous_commit == old_commit
    assert summary.current_commit == _head_commit(repository_path)
    assert summary.changed_files == 2
    assert summary.deleted_files == 1
    assert summary.unchanged_files == 1
    assert summary.search_documents_updated == 2
    assert summary.embeddings_indexed == 0

    stable_structure = get_file_structure(repository.id, "stable.py")
    assert stable_structure is not None
    assert stable_structure.object_id == old_structure.object_id
    assert get_file_structure(repository.id, "changed.py").symbols[0].name == "after"
    assert get_file_structure(repository.id, "removed.py") is None


def test_graph_cache_is_invalidated_after_refresh(refresh_fixture, monkeypatch):
    repository, repository_path, _ = refresh_fixture
    old_files = list_files(repository.id)
    old_head = repository.head_commit
    old_revision = graph_revision(repository.id, old_head, old_files)

    monkeypatch.setattr(graph_service, "WORKSPACE", repository_path.parent)
    monkeypatch.setattr(repository_files, "WORKSPACE", repository_path.parent)
    monkeypatch.setattr(graph_store, "DB_PATH", repository_path.parent / "graph.db")

    first = build_graph(repository.id)
    assert first.cache_source == "build"
    assert first.head_commit == old_head

    summary = refresh_repository_snapshot(repository, repository_path)
    assert summary.current_commit != summary.previous_commit
    assert graph_store.get_cached_graph(repository.id, old_revision) is None

    second = build_graph(repository.id)
    assert second.cache_source == "build"
    assert second.head_commit == summary.current_commit
    paths = {node.path for node in second.nodes if node.type == GraphNodeType.FILE}
    assert "added.py" in paths
    assert "removed.py" not in paths


def test_failed_database_update_restores_old_repository_snapshot(
    refresh_fixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository, repository_path, _ = refresh_fixture
    old_commit = _head_commit(repository_path)

    import app.services.repository_refresh as refresh_service

    def fail_update(*args, **kwargs):
        raise RuntimeError("simulated database failure")

    monkeypatch.setattr(
        refresh_service,
        "apply_repository_refresh",
        fail_update,
    )

    with pytest.raises(RuntimeError, match="simulated database failure"):
        refresh_service.refresh_repository_snapshot(repository, repository_path)

    assert _head_commit(repository_path) == old_commit
    assert "removed.py" in {file.path for file in list_files(repository.id)}


def test_refresh_reports_remaining_embedding_batch_as_partial(
    refresh_fixture,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repository, repository_path, _ = refresh_fixture
    import app.services.repository_refresh as refresh_service

    refresh_service.settings.embedding_provider = "ollama"
    monkeypatch.setattr(
        refresh_service,
        "index_embeddings",
        lambda *_: EmbeddingSummary(
            repository_id=repository.id,
            indexed_chunks=5,
            skipped_chunks=0,
            provider="ollama",
            model="nomic-embed-text",
            dimensions=768,
            more_chunks_available=True,
        ),
    )

    summary = refresh_repository_snapshot(repository, repository_path)

    assert summary.embeddings_indexed == 5
    assert summary.embedding_status == "partial"
    assert any("more chunks to process" in warning for warning in summary.warnings)
