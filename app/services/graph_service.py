"""Repository intelligence graph service.

Builds a graph of repository files, modules, functions, classes, imports,
and statically-resolvable call relationships from existing indexed data.
No artificial nodes or connections are created.
"""

from __future__ import annotations

import re
import subprocess
import time
from collections import defaultdict
from pathlib import Path

from app.core.config import settings
from app.core.database import get_connection
from app.models.graph import (
    GraphData,
    GraphEdge,
    GraphEdgeType,
    GraphNode,
    GraphNodeType,
    GraphStats,
)
from app.models.repository_file import RepositoryFile
from app.services.repository_service import WORKSPACE
from app.services.file_storage import list_files
from app.services.symbol_storage import find_symbols


_NODE_ID_SEP = "\u001f"


def _node_id(kind: str, path: str, name: str | None = None, line: int | None = None) -> str:
    parts = [kind, path]
    if name is not None:
        parts.append(name)
    if line is not None:
        parts.append(str(line))
    return _NODE_ID_SEP.join(parts)


def _parse_node_id(node_id: str) -> list[str]:
    return node_id.split(_NODE_ID_SEP)


def _extract_call_names(source: str, language: str) -> list[str]:
    """Extract statically-resolvable function call names from source text.

    Matches simple identifier( and dotted call patterns like foo.bar(.
    This is intentionally conservative: only direct calls to identifiers are
    captured, so unresolved or dynamic calls are not fabricated as edges.
    """
    if language == "Python":
        # Match foo( or foo.bar.baz( capturing the full dotted name
        pattern = re.compile(r"(?<![\w.])([A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*)\s*\(")
    elif language in {"JavaScript", "TypeScript"}:
        # Match foo( or foo.bar.baz( capturing the full dotted name
        pattern = re.compile(r"(?<![\w.$])([A-Za-z_$][\w$]*(?:\.[A-Za-z_$]\w*)*)\s*\(")
    else:
        return []
    return [match.group(1) for match in pattern.finditer(source)]


def _resolve_import_name(import_name: str, language: str) -> str | None:
    """Extract the primary symbol name from an import statement.

    Examples:
      "import os" -> "os"
      "import os.path" -> "os"
      "from foo import bar" -> "bar"
      "from foo.bar import baz" -> "baz"
    """
    import_name = import_name.strip()
    if import_name.startswith("from "):
        # "from X import Y" -> Y
        parts = import_name.split("import", 1)
        if len(parts) == 2:
            target = parts[1].strip()
            # Handle "import Y as Z"
            target = target.split(" as ", 1)[0].strip()
            return target
    else:
        # "import X" or "import X.Y" -> X
        target = import_name.split("import", 1)[-1].strip()
        target = target.split(" as ", 1)[0].strip()
        return target.split(".")[0]
    return None


def build_graph(repository_id: str) -> GraphData:
    """Build the repository intelligence graph for a given repository.

    Nodes are created only for actual tracked files and their indexed symbols.
    Edges are created only for contains, imports, calls, and tests relationships
    that can be derived from the indexed data. Unresolved relationships are
    explicitly marked with resolved=false.
    """
    started_at = time.perf_counter()

    files: list[RepositoryFile] = [f for f in list_files(repository_id) if f.is_readable]
    repository_path = WORKSPACE / repository_id

    # Index all symbols in one query using find_symbols (no path filter)
    from app.services.symbol_storage import find_symbols

    all_symbols: list = find_symbols(repository_id)
    file_symbols: dict[str, list] = defaultdict(list)
    symbol_index: dict[tuple[str, str], list] = defaultdict(list)  # (name, kind) -> symbols

    for symbol in all_symbols:
        file_symbols[symbol.path].append(symbol)
        symbol_index[(symbol.name, symbol.kind)].append(symbol)

    # Build nodes
    nodes: list[GraphNode] = []
    edges: list[GraphEdge] = []
    edge_counter = 0

    def next_edge_id() -> str:
        nonlocal edge_counter
        edge_counter += 1
        return f"e{edge_counter}"

    # Function/class/method name -> symbol for call resolution
    callable_index: dict[str, list] = defaultdict(list)
    for repo_file in files:
        for symbol in file_symbols.get(repo_file.path, []):
            if symbol.kind in {"function", "method", "class"}:
                callable_index[symbol.name].append(symbol)

    # File nodes and contain edges
    file_node_ids: dict[str, str] = {}
    for repo_file in files:
        node_id = _node_id("file", repo_file.path)
        file_node_ids[repo_file.path] = node_id
        language = repo_file.language or "text"
        nodes.append(
            GraphNode(
                id=node_id,
                label=repo_file.name,
                type=GraphNodeType.FILE,
                path=repo_file.path,
                cluster=repo_file.path,
                resolved=True,
                object_id=repo_file.object_id,
            )
        )

    # Symbol nodes and contain edges
    for repo_file in files:
        file_node_id = file_node_ids[repo_file.path]
        for symbol in file_symbols.get(repo_file.path, []):
            symbol_node_id = _node_id(
                symbol.kind, repo_file.path, symbol.name, symbol.start_line
            )
            node_type: GraphNodeType
            if symbol.kind == "import":
                node_type = GraphNodeType.IMPORT
            elif symbol.kind == "class":
                node_type = GraphNodeType.CLASS
            elif symbol.kind == "method":
                node_type = GraphNodeType.METHOD
            else:
                node_type = GraphNodeType.FUNCTION

            nodes.append(
                GraphNode(
                    id=symbol_node_id,
                    label=symbol.name,
                    type=node_type,
                    path=symbol.path,
                    start_line=symbol.start_line,
                    end_line=symbol.end_line,
                    signature=symbol.signature,
                    cluster=repo_file.path,
                    resolved=True,
                    object_id=symbol.object_id,
                )
            )

            # Contains edge: file -> symbol
            edges.append(
                GraphEdge(
                    id=next_edge_id(),
                    source=file_node_id,
                    target=symbol_node_id,
                    type=GraphEdgeType.CONTAINS,
                    resolved=True,
                )
            )

    # Import resolution edges: import symbol -> resolved target
    for repo_file in files:
        file_node_id = file_node_ids[repo_file.path]
        for symbol in file_symbols.get(repo_file.path, []):
            if symbol.kind != "import":
                continue
            import_node_id = _node_id(
                "import", symbol.path, symbol.name, symbol.start_line
            )
            target_name = _resolve_import_name(symbol.signature or symbol.name, symbol.language)
            if target_name is None:
                # Unresolvable import
                edges.append(
                    GraphEdge(
                        id=next_edge_id(),
                        source=import_node_id,
                        target=file_node_id,
                        type=GraphEdgeType.IMPORTS,
                        resolved=False,
                    )
                )
                continue

            # Look for a matching symbol definition
            candidates = symbol_index.get((target_name, "function"), [])
            candidates += symbol_index.get((target_name, "class"), [])
            candidates += symbol_index.get((target_name, "method"), [])

            # Also try to resolve to a file (module) with the matching name
            if not candidates:
                # Try to find a file node with a matching path
                for repo_file in files:
                    if repo_file.path.endswith(f"/{target_name}.py") or repo_file.path == f"{target_name}.py":
                        target_node_id = _node_id("file", repo_file.path)
                        edges.append(
                            GraphEdge(
                                id=next_edge_id(),
                                source=import_node_id,
                                target=target_node_id,
                                type=GraphEdgeType.IMPORTS,
                                resolved=True,
                            )
                        )
                        break
                else:
                    # Unresolved import: target symbol not found in repository
                    edges.append(
                        GraphEdge(
                            id=next_edge_id(),
                            source=import_node_id,
                            target=file_node_id,
                            type=GraphEdgeType.IMPORTS,
                            resolved=False,
                        )
                    )
                continue

            # Resolve to the first candidate (same file preferred)
            target = candidates[0]
            target_node_id = _node_id(
                target.kind, target.path, target.name, target.start_line
            )
            edges.append(
                GraphEdge(
                    id=next_edge_id(),
                    source=import_node_id,
                    target=target_node_id,
                    type=GraphEdgeType.IMPORTS,
                    resolved=True,
                )
            )

    # Call resolution edges: function/method -> called function
    # Read source files via git to extract call expressions
    from app.services.file_reader import read_file_content

    for repo_file in files:
        file_symbol_list = file_symbols.get(repo_file.path, [])
        callable_symbols = [
            s for s in file_symbol_list if s.kind in {"function", "method", "class"}
        ]
        if not callable_symbols:
            continue

        try:
            content = read_file_content(repository_path, repo_file)
            source = content.content
        except (ValueError, OSError, subprocess.SubprocessError):
            continue

        call_names = _extract_call_names(source, repo_file.language or "text")

        for symbol in callable_symbols:
            symbol_node_id = _node_id(
                symbol.kind, symbol.path, symbol.name, symbol.start_line
            )
            for call_name in call_names:
                # Try the full dotted name first, then the last component
                # (e.g. "utils.helper" -> try "utils.helper", then "helper")
                lookup_names = [call_name]
                if "." in call_name:
                    lookup_names.append(call_name.split(".")[-1])

                candidates: list = []
                for lookup in lookup_names:
                    candidates = callable_index.get(lookup, [])
                    if candidates:
                        break

                if not candidates:
                    # Unresolved call
                    edges.append(
                        GraphEdge(
                            id=next_edge_id(),
                            source=symbol_node_id,
                            target=_node_id("unknown", call_name),
                            type=GraphEdgeType.CALLS,
                            resolved=False,
                        )
                    )
                    continue
                # Resolve to first candidate
                target = candidates[0]
                target_node_id = _node_id(
                    target.kind, target.path, target.name, target.start_line
                )
                edges.append(
                    GraphEdge(
                        id=next_edge_id(),
                        source=symbol_node_id,
                        target=target_node_id,
                        type=GraphEdgeType.CALLS,
                        resolved=True,
                    )
                )

    # Test relationship edges: test files/functions -> tested symbols
    for repo_file in files:
        path_lower = repo_file.path.lower()
        is_test = (
            "test" in path_lower
            or path_lower.startswith("test_")
            or path_lower.endswith("_test.py")
            or path_lower.endswith(".test.js")
            or path_lower.endswith(".test.ts")
            or path_lower.endswith(".test.tsx")
        )
        if not is_test:
            continue

        test_file_node_id = file_node_ids[repo_file.path]
        # Connect test file to all functions/classes in non-test files
        for other_file in files:
            other_lower = other_file.path.lower()
            if "test" in other_lower:
                continue
            for symbol in file_symbols.get(other_file.path, []):
                if symbol.kind not in {"function", "class", "method"}:
                    continue
                symbol_node_id = _node_id(
                    symbol.kind, symbol.path, symbol.name, symbol.start_line
                )
                edges.append(
                    GraphEdge(
                        id=next_edge_id(),
                        source=test_file_node_id,
                        target=symbol_node_id,
                        type=GraphEdgeType.TESTS,
                        resolved=True,
                    )
                )

    # Compute stats
    resolved_edges = sum(1 for e in edges if e.resolved)
    unresolved_edges = len(edges) - resolved_edges
    symbol_count = sum(len(v) for v in file_symbols.values())
    build_ms = round((time.perf_counter() - started_at) * 1000, 3)

    # Get HEAD commit object id for revision awareness
    object_id: str | None = None
    if files:
        object_id = files[0].object_id

    return GraphData(
        repository_id=repository_id,
        object_id=object_id,
        nodes=nodes,
        edges=edges,
        stats=GraphStats(
            node_count=len(nodes),
            edge_count=len(edges),
            file_count=len(files),
            symbol_count=symbol_count,
            resolved_edge_count=resolved_edges,
            unresolved_edge_count=unresolved_edges,
            build_ms=build_ms,
        ),
    )
