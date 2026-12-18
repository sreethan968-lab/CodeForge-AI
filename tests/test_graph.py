"""Tests for the repository intelligence graph extraction service and API."""

import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient

from app.api import repository_files
from app.core import database
from app.services import graph_service
from app.main import app
from app.models.graph import (
    GraphEdge,
    GraphEdgeType,
    GraphNode,
    GraphNodeType,
)
from app.models.repository import RepositoryMetadata
from app.services.file_indexer import MAX_FILE_SIZE, index_repository
from app.services.file_storage import save_files
from app.services.graph_service import build_graph
from app.services.repository_storage import save_repository
from app.services.symbol_indexer import index_repository_structure


client = TestClient(app)


@pytest.fixture
def indexed_repository(tmp_path, monkeypatch):
    monkeypatch.setattr(
        database,
        "DATABASE_PATH",
        tmp_path / "test.db",
    )
    database.initialize_database()

    repository_id = "b" * 32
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
        "import utils\n\ndef main():\n    utils.helper()\n\ndef helper():\n    return 42\n",
        encoding="utf-8",
    )
    (source_directory / "utils.py").write_text(
        "def helper():\n    return 42\n",
        encoding="utf-8",
    )
    (worktree / "image.png").write_bytes(b"\x89PNG\x00")
    (worktree / "large.txt").write_bytes(b"x" * (MAX_FILE_SIZE + 1))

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
    monkeypatch.setattr(
        graph_service,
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
    index_repository_structure(repository_id, repository_path, files)

    return repository_id


def test_build_graph_nodes_include_files_and_functions(indexed_repository):
    graph = build_graph(indexed_repository)

    file_nodes = [n for n in graph.nodes if n.type == GraphNodeType.FILE]
    function_nodes = [n for n in graph.nodes if n.type == GraphNodeType.FUNCTION]

    assert len(file_nodes) == 2  # src/main.py and src/utils.py (image/large excluded)
    assert len(function_nodes) >= 3  # main, helper in main.py, helper in utils.py

    paths = {n.path for n in file_nodes}
    assert "src/main.py" in paths
    assert "src/utils.py" in paths


def test_build_graph_contains_edges_from_files_to_symbols(indexed_repository):
    graph = build_graph(indexed_repository)

    contains_edges = [e for e in graph.edges if e.type == GraphEdgeType.CONTAINS]
    assert len(contains_edges) > 0

    for edge in contains_edges[:5]:
        assert edge.resolved is True


def test_build_graph_imports_resolve_to_definitions(indexed_repository):
    graph = build_graph(indexed_repository)

    # main.py imports utils and calls utils.helper
    import_edges = [e for e in graph.edges if e.type == GraphEdgeType.IMPORTS]
    # There should be at least one import edge from "import utils"
    assert len(import_edges) >= 1

    # At least one import should be resolved (to the utils.py helper or module)
    resolved = [e for e in import_edges if e.resolved]
    assert len(resolved) >= 1


def test_build_graph_calls_detected(indexed_repository):
    graph = build_graph(indexed_repository)

    call_edges = [e for e in graph.edges if e.type == GraphEdgeType.CALLS]
    # main() calls utils.helper()
    assert len(call_edges) >= 1

    # At least one call should be resolved
    resolved_calls = [e for e in call_edges if e.resolved]
    assert len(resolved_calls) >= 1


def test_build_graph_reports_unresolved_relationships(indexed_repository):
    graph = build_graph(indexed_repository)

    unresolved = [e for e in graph.edges if not e.resolved]
    # There may or may not be unresolved edges depending on the fixture,
    # but the graph should correctly report counts
    assert isinstance(unresolved, list)
    assert graph.stats.unresolved_edge_count == len(unresolved)


def test_build_graph_stats_are_consistent(indexed_repository):
    graph = build_graph(indexed_repository)

    assert graph.stats.node_count == len(graph.nodes)
    assert graph.stats.edge_count == len(graph.edges)
    assert graph.stats.file_count == len([n for n in graph.nodes if n.type == GraphNodeType.FILE])
    assert graph.stats.resolved_edge_count + graph.stats.unresolved_edge_count == len(graph.edges)


def test_build_graph_object_id_is_set(indexed_repository):
    graph = build_graph(indexed_repository)

    assert graph.object_id is not None
    assert len(graph.object_id) == 40  # Git SHA


def test_build_graph_is_idempotent(indexed_repository):
    graph1 = build_graph(indexed_repository)
    graph2 = build_graph(indexed_repository)

    assert graph1.stats.node_count == graph2.stats.node_count
    assert graph1.stats.edge_count == graph2.stats.edge_count


def test_graph_api_endpoint_returns_graph(indexed_repository):
    response = client.get(f"/repositories/{indexed_repository}/graph")

    assert response.status_code == 200
    body = response.json()

    assert body["repository_id"] == indexed_repository
    assert body["object_id"] is not None
    assert len(body["nodes"]) > 0
    assert len(body["edges"]) > 0
    assert body["stats"]["node_count"] == len(body["nodes"])
    assert body["stats"]["edge_count"] == len(body["edges"])


def test_graph_api_endpoint_404_for_unknown_repository():
    response = client.get("/repositories/" + "c" * 32 + "/graph")
    assert response.status_code == 404


def test_graph_nodes_have_valid_types(indexed_repository):
    graph = build_graph(indexed_repository)

    valid_types = {
        GraphNodeType.FILE,
        GraphNodeType.FUNCTION,
        GraphNodeType.CLASS,
        GraphNodeType.METHOD,
        GraphNodeType.IMPORT,
    }
    for node in graph.nodes:
        assert node.type in valid_types
        assert node.id is not None
        assert node.label is not None


def test_graph_edges_have_valid_types(indexed_repository):
    graph = build_graph(indexed_repository)

    valid_types = {
        GraphEdgeType.CONTAINS,
        GraphEdgeType.IMPORTS,
        GraphEdgeType.CALLS,
        GraphEdgeType.TESTS,
    }
    for edge in graph.edges:
        assert edge.type in valid_types
        # Edge source and target should reference existing nodes
        assert any(n.id == edge.source for n in graph.nodes)
        assert any(n.id == edge.target for n in graph.nodes)


def test_graph_does_not_include_unreadable_or_binary_files(indexed_repository):
    graph = build_graph(indexed_repository)

    paths = {n.path for n in graph.nodes}
    assert "image.png" not in paths
    assert "large.txt" not in paths
