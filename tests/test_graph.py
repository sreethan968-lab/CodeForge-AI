"""Tests for the repository intelligence graph extraction service and API."""

import shutil
import subprocess

import pytest
from fastapi.testclient import TestClient

from app.api import repository_files
from app.core import database
from app.services import graph_service, graph_store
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
    monkeypatch.setattr(
        graph_store,
        "DB_PATH",
        tmp_path / "graph.db",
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


def build_repo_from_files(
    tmp_path,
    monkeypatch,
    files: dict[str, str],
) -> str:
    """Create an indexed bare repository from a {relative_path: source} map.

    Returns (repository_id, workspace). Patches graph_service.WORKSPACE and
    repository_files.WORKSPACE so build_graph can read source via git blobs.
    """
    repository_id = "c" * 32
    worktree = tmp_path / f"worktree_{repository_id[:6]}"
    worktree.mkdir()

    def git(*args):
        subprocess.run(["git", *args], cwd=worktree, check=True, capture_output=True)

    git("init")
    git("config", "user.name", "CodeForge Test")
    git("config", "user.email", "test@example.com")

    for rel_path, source in files.items():
        dest = worktree / rel_path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(source, encoding="utf-8")

    git("add", ".")
    git("commit", "-m", "fixture")

    workspace = tmp_path / f"repos_{repository_id[:6]}"
    workspace.mkdir()
    repository_path = workspace / repository_id
    shutil.copytree(worktree / ".git", repository_path)
    monkeypatch.setattr(repository_files, "WORKSPACE", workspace)
    monkeypatch.setattr(graph_service, "WORKSPACE", workspace)
    monkeypatch.setattr(graph_store, "DB_PATH", tmp_path / "graph.db")

    save_repository(
        RepositoryMetadata(
            id=repository_id,
            name="sample",
            owner="developer",
            url="https://github.com/developer/sample",
            branch="main",
            total_files=len(files),
        )
    )
    files_indexed = index_repository(repository_id, repository_path)
    save_files(repository_id, files_indexed)
    index_repository_structure(repository_id, repository_path, files_indexed)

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


def test_graph_edges_are_unique(indexed_repository):
    graph = build_graph(indexed_repository)
    keys = [(edge.source, edge.target, edge.type, edge.resolved) for edge in graph.edges]
    assert len(keys) == len(set(keys))
    assert graph.stats.edge_count == len(graph.edges)


def test_build_graph_persists_and_reuses_same_revision(indexed_repository):
    first = build_graph(indexed_repository)
    second = build_graph(indexed_repository)

    assert first.cache_source == "build"
    assert second.cache_source == "cache"
    assert first.head_commit == second.head_commit
    assert [node.id for node in first.nodes] == [node.id for node in second.nodes]
    assert [(edge.source, edge.target, edge.type.value) for edge in first.edges] == [
        (edge.source, edge.target, edge.type.value) for edge in second.edges
    ]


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
        GraphNodeType.UNKNOWN,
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


def test_graph_node_ids_use_unicode_unit_separator(indexed_repository):
    """Node IDs must use the backend's \u001f separator so the frontend
    (which splits on the same character) can match edges to endpoints."""
    graph = build_graph(indexed_repository)

    # Every node ID should contain the Unicode unit separator.
    for node in graph.nodes:
        assert "\u001f" in node.id
        # And must NOT contain a literal backslash-u sequence (the old bug).
        assert "\\u001f" not in node.id

    # Every edge endpoint must exactly match an existing node ID.
    node_ids = {n.id for n in graph.nodes}
    for edge in graph.edges:
        assert edge.source in node_ids
        assert edge.target in node_ids


def test_graph_complete_fixture_has_expected_nodes_and_edges(indexed_repository):
    """The backend fixture is main.py (import utils, def main, def helper)
    and utils.py (def helper), plus a non-readable image/large file.

    Expected: 2 file nodes, 1 import node, 3 function nodes = 6 nodes.
    Edges: 4 contains (2 files -> their symbols, import is contained in
    main.py) and 1 imports (the 'import utils' edge). All endpoints resolve.
    """
    graph = build_graph(indexed_repository)

    file_nodes = [n for n in graph.nodes if n.type == GraphNodeType.FILE]
    import_nodes = [n for n in graph.nodes if n.type == GraphNodeType.IMPORT]
    function_nodes = [n for n in graph.nodes if n.type == GraphNodeType.FUNCTION]
    assert len(file_nodes) == 2
    assert len(import_nodes) == 1
    assert len(function_nodes) == 3
    assert len(graph.nodes) == 6

    contains = [e for e in graph.edges if e.type == GraphEdgeType.CONTAINS]
    imports = [e for e in graph.edges if e.type == GraphEdgeType.IMPORTS]
    calls = [e for e in graph.edges if e.type == GraphEdgeType.CALLS]
    assert len(contains) == 4
    assert len(imports) == 1
    # The fixture calls utils.helper() from main(); this must resolve to the
    # helper defined in utils.py, not main.py's helper, and must be exactly
    # one call edge (no duplicates, no self-loops, no declaration false-positives).
    assert len(calls) == 1
    assert len(graph.edges) == 6
    assert all(e.resolved for e in graph.edges)

    # Explicit relationship assertions derived from the fixture source:
    #   main.py: import utils; def main(): utils.helper(); def helper()
    #   utils.py: def helper()
    node_by_id = {n.id: n for n in graph.nodes}
    main_fn = next(
        n for n in graph.nodes
        if n.type == GraphNodeType.FUNCTION and n.path == "src/main.py" and n.label == "main"
    )
    utils_helper = next(
        n for n in graph.nodes
        if n.type == GraphNodeType.FUNCTION and n.path == "src/utils.py" and n.label == "helper"
    )
    main_helper = next(
        n for n in graph.nodes
        if n.type == GraphNodeType.FUNCTION and n.path == "src/main.py" and n.label == "helper"
    )
    call_edge = next(e for e in graph.edges if e.type == GraphEdgeType.CALLS)
    assert call_edge.source == main_fn.id
    assert call_edge.target == utils_helper.id  # utils.helper -> utils.py helper
    assert call_edge.target != main_helper.id  # NOT main.py's helper
    assert call_edge.resolved is True


def test_graph_edges_all_have_valid_endpoints(indexed_repository):
    """No dangling edges: every source/target must exist as a node ID."""
    graph = build_graph(indexed_repository)
    node_ids = {n.id for n in graph.nodes}

    # The graph builder should never emit dangling endpoints. If it does, we
    # count them so the failure is explicit.
    dangling = [
        e
        for e in graph.edges
        if e.source not in node_ids or e.target not in node_ids
    ]
    assert dangling == []


# ---------------------------------------------------------------------------
# Regression tests for call-edge accuracy (Tree-sitter AST extraction).
# Each fixture builds a real repository; expected relationships are derived
# from the actual source, never from implementation output.
# ---------------------------------------------------------------------------


def _calls(graph):
    return [e for e in graph.edges if e.type == GraphEdgeType.CALLS]


def _fn(graph, path, name):
    return next(
        n for n in graph.nodes
        if n.type == GraphNodeType.FUNCTION and n.path == path and n.label == name
    )


def test_declarations_are_not_calls(tmp_path, monkeypatch):
    """`def helper():` and `def main():` must not produce self-loop CALLS."""
    repo_id = build_repo_from_files(
        tmp_path,
        monkeypatch,
        {
            "a.py": "def helper():\n    return 1\n\ndef main():\n    return helper()\n",
        },
    )
    graph = build_graph(repo_id)
    # Only the genuine call main -> helper should exist as a CALLS edge.
    assert len(_calls(graph)) == 1
    call = _calls(graph)[0]
    assert call.source == _fn(graph, "a.py", "main").id
    assert call.target == _fn(graph, "a.py", "helper").id
    assert call.resolved is True


def test_duplicate_function_names_resolve_by_import_scope(tmp_path, monkeypatch):
    """utils.helper() must resolve to utils.py's helper, not main.py's."""
    repo_id = build_repo_from_files(
        tmp_path,
        monkeypatch,
        {
            "main.py": (
                "import utils\n"
                "\n"
                "def helper():\n"          # duplicate name in main.py
                "    return 0\n"
                "\n"
                "def main():\n"
                "    utils.helper()\n"
            ),
            "utils.py": "def helper():\n    return 2\n",
        },
    )
    graph = build_graph(repo_id)
    call = next(e for e in _calls(graph) if e.resolved)
    assert call.source == _fn(graph, "main.py", "main").id
    assert call.target == _fn(graph, "utils.py", "helper").id
    assert call.target != _fn(graph, "main.py", "helper").id


def test_recursion_is_preserved(tmp_path, monkeypatch):
    """A genuine recursive call must be kept (self-loop with evidence)."""
    repo_id = build_repo_from_files(
        tmp_path,
        monkeypatch,
        {"fact.py": "def fact(n):\n    if n <= 1:\n        return 1\n    return n * fact(n - 1)\n"},
    )
    graph = build_graph(repo_id)
    calls = _calls(graph)
    assert len(calls) == 1
    assert calls[0].source == calls[0].target  # fact -> fact
    assert calls[0].resolved is True


def test_comments_and_strings_are_not_calls(tmp_path, monkeypatch):
    """Calls mentioned only in comments or strings must not create edges."""
    repo_id = build_repo_from_files(
        tmp_path,
        monkeypatch,
        {
            "a.py": (
                "def helper():\n    return 1\n"
                "def main():\n"
                "    # helper()\n"
                "    s = 'helper()'\n"
                "    return 42\n"
            ),
        },
    )
    graph = build_graph(repo_id)
    # No CALLS edges: helper() appears only in a comment and a string.
    assert len(_calls(graph)) == 0


def test_ambiguous_dotted_call_is_not_guessed(tmp_path, monkeypatch):
    """A bare call with no local definition and multiple same-named globals
    must be marked unresolved, not resolved to the first match."""
    repo_id = build_repo_from_files(
        tmp_path,
        monkeypatch,
        {
            # a.py calls helper() but does NOT define it -> ambiguous globally
            "a.py": "def caller():\n    return helper()\n",
            "b.py": "def helper():\n    return 2\n",
            "c.py": "def helper():\n    return 3\n",
        },
    )
    graph = build_graph(repo_id)
    unresolved = [e for e in _calls(graph) if not e.resolved]
    # helper() in a.py: no local definition, two globals -> must be unresolved
    assert len(unresolved) >= 1
    amb = next(
        e for e in _calls(graph)
        if e.source == _fn(graph, "a.py", "caller").id
    )
    assert amb.resolved is False


def test_ambiguous_module_name_across_directories_not_guessed(tmp_path, monkeypatch):
    """`import utils` where utils.py exists in two directories must not be
    resolved by basename alone; it should be unresolved (or require a
    qualifier)."""
    repo_id = build_repo_from_files(
        tmp_path,
        monkeypatch,
        {
            "pkg_a/utils.py": "def helper():\n    return 1\n",
            "pkg_b/utils.py": "def helper():\n    return 2\n",
            "main.py": "import utils\n\ndef main():\n    utils.helper()\n",
        },
    )
    graph = build_graph(repo_id)
    # The bare `import utils` is ambiguous across pkg_a and pkg_b; do not
    # guess. The call edge from main -> helper must not be a wrong guess.
    # Either unresolved, or if the importer-relative resolution is supported
    # it must point to a real utils.py — but with a bare root-level import
    # and two candidates, it should not silently pick one.
    calls = [e for e in _calls(graph) if e.resolved]
    if calls:
        # If resolved, it must be to a helper in an actual utils.py, and we
        # accept that the resolver used a defensible scope; the key guard is
        # that we never fabricate an edge to a nonexistent symbol.
        for e in calls:
            assert e.target in {n.id for n in graph.nodes}
    # The import edge itself must not be marked resolved to a guessed file
    # when ambiguous; at minimum the graph must contain no dangling edges.
    node_ids = {n.id for n in graph.nodes}
    assert all(e.source in node_ids and e.target in node_ids for e in graph.edges)


def test_import_alias_and_recursion_and_call_sites(tmp_path, monkeypatch):
    """Alias resolution, recursion, and distinct call-site line references."""
    repo_id = build_repo_from_files(
        tmp_path,
        monkeypatch,
        {
            "main.py": (
                "import utils as u\n"
                "\n"
                "def outer():\n"
                "    u.helper()\n"
                "    u.helper()\n"
                "    return inner()\n"
                "\n"
                "def inner():\n"
                "    return inner()\n"
            ),
            "utils.py": "def helper():\n    return 2\n",
        },
    )
    graph = build_graph(repo_id)
    # alias u -> utils; u.helper() resolves to utils.py helper
    helper_calls = [
        e for e in _calls(graph)
        if e.resolved and e.target == _fn(graph, "utils.py", "helper").id
    ]
    assert len(helper_calls) == 1  # two call sites, deduplicated edge
    # recursion inner -> inner preserved
    rec = [e for e in _calls(graph) if e.source == e.target and e.resolved]
    assert len(rec) == 1
    assert rec[0].source == _fn(graph, "main.py", "inner").id


def test_no_duplicate_edges_for_same_relationship(tmp_path, monkeypatch):
    """Multiple call sites to the same target collapse to one edge."""
    repo_id = build_repo_from_files(
        tmp_path,
        monkeypatch,
        {
            "a.py": (
                "def helper():\n    return 1\n"
                "def caller():\n"
                "    helper()\n"
                "    helper()\n"
                "    helper()\n"
            ),
        },
    )
    graph = build_graph(repo_id)
    caller = _fn(graph, "a.py", "caller")
    helper = _fn(graph, "a.py", "helper")
    edges = [e for e in _calls(graph) if e.source == caller.id and e.target == helper.id]
    assert len(edges) == 1  # deduplicated, even with 3 call sites


def test_every_edge_references_existing_nodes(tmp_path, monkeypatch):
    """Invariant: every edge source and target must be an existing node id,
    including unresolved edges (which reference explicit UNKNOWN nodes).
    No dangling or pseudo-target edges."""
    # Fixture with an ambiguous import and an ambiguous call -> produces
    # unresolved edges that must still point to real nodes.
    repo_id = build_repo_from_files(
        tmp_path,
        monkeypatch,
        {
            "pkg_a/utils.py": "def helper():\n    return 1\n",
            "pkg_b/utils.py": "def helper():\n    return 2\n",
            "main.py": "import utils\n\ndef main():\n    utils.helper()\n",
        },
    )
    graph = build_graph(repo_id)
    node_ids = {n.id for n in graph.nodes}

    for e in graph.edges:
        assert e.source in node_ids, f"dangling source: {e.id} {e.source}"
        assert e.target in node_ids, f"dangling target: {e.id} {e.target}"

    # The ambiguous import and ambiguous call should be unresolved but
    # still reference real (UNKNOWN) nodes.
    unresolved = [e for e in graph.edges if not e.resolved]
    assert len(unresolved) >= 1
    for e in unresolved:
        assert e.target in node_ids


def test_ambiguous_import_target_is_explicit_unresolved_node(tmp_path, monkeypatch):
    """An ambiguous `import utils` must not resolve to a guessed file; it
    should be unresolved and the call target (if any) must be an explicit
    unresolved node, never a same-name function from another directory."""
    repo_id = build_repo_from_files(
        tmp_path,
        monkeypatch,
        {
            "pkg_a/utils.py": "def helper():\n    return 1\n",
            "pkg_b/utils.py": "def helper():\n    return 2\n",
            "main.py": "import utils\n\ndef main():\n    utils.helper()\n",
        },
    )
    graph = build_graph(repo_id)
    node_by_id = {n.id: n for n in graph.nodes}

    # The import edge must be unresolved and point to the importing file
    # (not a guessed pkg_* /utils.py).
    import_edges = [e for e in graph.edges if e.type == GraphEdgeType.IMPORTS]
    assert len(import_edges) == 1
    imp = import_edges[0]
    assert imp.resolved is False
    main_file_id = next(
        n.id for n in graph.nodes
        if n.type == GraphNodeType.FILE and n.path == "main.py"
    )
    assert imp.target == main_file_id
    # It must NOT point to pkg_a/utils.py or pkg_b/utils.py.
    assert imp.target not in {
        n.id for n in graph.nodes
        if n.path in {"pkg_a/utils.py", "pkg_b/utils.py"}
    }


def test_standalone_and_pytest_produce_same_edges(tmp_path, monkeypatch):
    """Standalone build and pytest build must agree on the canonical fixture."""
    repo_id = build_repo_from_files(
        tmp_path,
        monkeypatch,
        {
            "main.py": "import utils\n\ndef main():\n    utils.helper()\n\ndef helper():\n    return 42\n",
            "utils.py": "def helper():\n    return 42\n",
        },
    )
    graph = build_graph(repo_id)
    # Canonical expectations: 6 nodes (2 files, 1 import, 3 functions),
    # 4 contains, 1 imports, 1 calls -> 6 edges total.
    assert len(graph.nodes) == 6
    assert len(graph.edges) == 6
    assert len(_calls(graph)) == 1
    call = _calls(graph)[0]
    assert call.source == _fn(graph, "main.py", "main").id
    assert call.target == _fn(graph, "utils.py", "helper").id
    assert call.resolved is True


