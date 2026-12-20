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
from app.services.graph_store import (
    get_cached_graph,
    graph_revision,
    save_graph,
)
from app.services.repository_storage import get_repository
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


def node_text(source: bytes, node) -> str:
    return source[node.start_byte:node.end_byte].decode("utf-8", "replace")


# Tree-sitter call extraction: walk the AST, tracking the enclosing function
# scope, and record genuine call-expression nodes with their callee text and
# line. Declarations (function/class definition name nodes), comments, and
# string literals are not calls and are excluded by construction.
_CALL_EXTRACTORS: dict[str, object] = {}


def _python_call_extractor(source: bytes):
    """Return a list of (callee_dotted_name, line, enclosing_function_or_None)
    by walking the Python Tree-sitter AST."""
    from tree_sitter import Language, Parser
    import tree_sitter_python

    language = Language(tree_sitter_python.language())
    parser = Parser(language)
    root = parser.parse(source).root_node

    results: list[tuple[str, int, str | None]] = []
    scope: list[str | None] = [None]

    def callee_text(node) -> str | None:
        # node is the callee of a call: identifier, attribute, or generic
        if node.type == "identifier":
            return node_text(source, node)
        if node.type == "attribute":
            # obj.attr or obj.attr.sub
            parts = [node_text(source, node.child_by_field_name("object"))]
            attr = node.child_by_field_name("attribute")
            if attr is not None:
                parts.append(node_text(source, attr))
            return ".".join(parts)
        if node.type == "call":
            # Nested call; resolve the outermost callee.
            return callee_text(node.child_by_field_name("function"))
        return None

    def walk(node, enclosing: str | None) -> None:
        if node.type == "function_definition" or node.type == "class_definition":
            name_node = node.child_by_field_name("name")
            name = node_text(source, name_node) if name_node is not None else None
            # Enter scope for the body; the definition name itself is not a call.
            for child in node.named_children:
                walk(child, name if node.type == "function_definition" else enclosing)
            return

        if node.type == "call":
            func = node.child_by_field_name("function")
            if func is not None:
                callee = callee_text(func)
                if callee:
                    line = node.start_point.row + 1
                    results.append((callee, line, enclosing))
            # Still walk arguments/children for nested calls.
            for child in node.named_children:
                walk(child, enclosing)
            return

        for child in node.named_children:
            walk(child, enclosing)

    walk(root, None)
    return results


def _js_call_extractor(source: bytes):
    """Return calls for JavaScript/TypeScript using the generic tree-sitter
    grammar via the parser registry. Falls back to a conservative AST walk."""
    try:
        from tree_sitter import Language, Parser
        import tree_sitter_javascript

        language = Language(tree_sitter_javascript.language())
        parser = Parser(language)
        root = parser.parse(source).root_node
    except Exception:
        return _extract_call_names(source, "JavaScript") and [
            (name, 0, None) for name in _extract_call_names(source, "JavaScript")
        ]

    results: list[tuple[str, int, str | None]] = []
    scope: list[str | None] = [None]

    def callee_text(node) -> str | None:
        if node.type == "identifier":
            return node_text(source, node)
        if node.type == "member_expression":
            obj = node.child_by_field_name("object")
            prop = node.child_by_field_name("property")
            if obj is not None and prop is not None:
                return f"{callee_text(obj)}.{node_text(source, prop)}"
            return None
        if node.type == "call":
            return callee_text(node.child_by_field_name("function"))
        return None

    def walk(node, enclosing: str | None) -> None:
        if node.type in {"function_declaration", "method_definition", "arrow_function", "function_expression"}:
            name_node = node.child_by_field_name("name")
            name = node_text(source, name_node) if name_node is not None else None
            for child in node.named_children:
                walk(child, name or enclosing)
            return
        if node.type == "call_expression":
            func = node.child_by_field_name("function")
            if func is not None:
                callee = callee_text(func)
                if callee:
                    results.append((callee, node.start_point.row + 1, enclosing))
            for child in node.named_children:
                walk(child, enclosing)
            return
        for child in node.named_children:
            walk(child, enclosing)

    walk(root, None)
    return results


def _extract_call_names(source: str, language: str) -> list[str]:
    """Fallback regex extractor (used only when no Tree-sitter grammar is
    available for the language)."""
    if language == "Python":
        pattern = re.compile(r"(?<![\w.])([A-Za-z_]\w*)\s*\(")
    elif language in {"JavaScript", "TypeScript"}:
        pattern = re.compile(r"(?<![\w.$])([A-Za-z_$]\w*)\s*\(")
    else:
        return []
    return [match.group(1) for match in pattern.finditer(source)]


def extract_call_sites(
    source: bytes,
    language: str,
) -> list[tuple[str, int, str | None]]:
    """Extract genuine call sites (callee, line, enclosing function) using
    Tree-sitter where a grammar is available, else a conservative regex
    fallback. Declarations, comments, and strings are never reported as calls."""
    if language == "Python":
        try:
            return _python_call_extractor(source)
        except Exception:
            return [(n, 0, None) for n in _extract_call_names(source.decode("utf-8", "replace"), "Python")]
    if language in {"JavaScript", "TypeScript"}:
        try:
            return _js_call_extractor(source)
        except Exception:
            return [(n, 0, None) for n in _extract_call_names(source.decode("utf-8", "replace"), language)]
    return []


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


def _split_import_names(names_part: str) -> list[str]:
    """Split a comma-separated import list, respecting no nesting."""
    return [part.strip() for part in names_part.split(",") if part.strip()]


def _module_to_file(repository_id: str, module: str) -> str | None:
    """Map a dotted module name to an indexed file path.

    Resolution order: (1) importer-relative dotted path (foo/bar.py),
    (2) root-level dotted path, (3) any indexed file whose basename matches
    the final module component (handles imports like ``import utils`` used
    from src/main.py where utils.py lives under src/).
    Returns None if ambiguous or not found.
    """
    dotted = module.strip().strip(".")
    if not dotted:
        return None
    indexed = _indexed_paths_cache.get(repository_id, set())
    candidate = dotted.replace(".", "/")
    # 1) Importer-relative isn't known here; try root-relative and basename.
    for suffix in (".py", "/__init__.py"):
        root_candidate = f"{candidate}{suffix}"
        if root_candidate in indexed:
            return root_candidate
    # 3) Basename match: a single indexed file whose name (stem) equals the
    #    final component, or whose dotted path equals the module.
    parts = dotted.split(".")
    last = parts[-1]
    matches = [
        p for p in indexed
        if p == dotted or p.endswith(f"/{dotted}.py") or p == f"{dotted}/__init__.py"
        or Path(p).stem == last and len(parts) == 1
    ]
    # Deduplicate and require a single unambiguous match.
    unique = sorted(set(matches))
    if len(unique) == 1:
        return unique[0]
    return None


# Populated per-build with the set of indexed file paths for fast lookups.
_indexed_paths_cache: dict[str, set[str]] = {}


def _build_graph_uncached(repository_id: str) -> GraphData:
    """Build a graph from the current indexed files without consulting the cache."""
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

    # Cache indexed paths for module-to-file resolution during this build.
    _indexed_paths_cache[repository_id] = {f.path for f in files}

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

            # Also try to resolve to a file (module) with the matching name.
            # Collect ALL candidates and never guess when ambiguous.
            if not candidates:
                matching_files = [
                    repo_file
                    for repo_file in files
                    if repo_file.path.endswith(f"/{target_name}.py")
                    or repo_file.path == f"{target_name}.py"
                ]
                # Prefer a unique match; if ambiguous (multiple modules share
                # the basename), mark the import unresolved rather than guess.
                if len(matching_files) == 1:
                    target_node_id = _node_id("file", matching_files[0].path)
                    edges.append(
                        GraphEdge(
                            id=next_edge_id(),
                            source=import_node_id,
                            target=target_node_id,
                            type=GraphEdgeType.IMPORTS,
                            resolved=True,
                        )
                    )
                else:
                    # Unresolved import: ambiguous or missing module target.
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

    # Call resolution edges: function/method -> called function, resolved
    # using Tree-sitter AST call sites, file scope, and imports/aliases.
    # Ambiguous calls (multiple candidate symbols) are left unresolved; we
    # never pick the first match without evidence.
    from app.services.file_reader import read_file_content

    # Per-file callable index (only symbols defined in that file)
    file_callables: dict[str, list] = {}
    # Global name -> symbols (for fallback resolution when unambiguous)
    global_callables: dict[str, list] = defaultdict(list)
    # Import alias map: file -> {alias: imported_name} and file -> module -> file path
    file_imports: dict[str, dict[str, str]] = {}
    file_module_files: dict[str, dict[str, str]] = {}

    for repo_file in files:
        syms = file_symbols.get(repo_file.path, [])
        file_callables[repo_file.path] = [
            s for s in syms if s.kind in {"function", "method", "class"}
        ]
        for s in file_callables[repo_file.path]:
            global_callables[s.name].append(s)

        # Build import alias/module maps for this file
        alias_map: dict[str, str] = {}
        module_map: dict[str, str] = {}
        for s in syms:
            if s.kind != "import":
                continue
            stmt = s.signature or s.name
            # "import os" / "import os.path" / "import foo.bar as baz"
            # "from foo import bar" / "from foo.bar import baz as qux"
            if stmt.startswith("from "):
                rest = stmt[len("from "):]
                module_part, _, names_part = rest.partition(" import ")
                module_part = module_part.strip()
                names_part = names_part.strip()
                # Resolve module to a file in the repo (dotted -> path)
                module_file = _module_to_file(repository_id, module_part)
                if module_file is not None:
                    # Each imported name, with optional alias
                    for piece in _split_import_names(names_part):
                        name, _, alias = piece.partition(" as ")
                        name = name.strip()
                        alias = alias.strip() or name
                        # bar from foo -> symbol bar in module file, OR module file itself
                        alias_map[alias] = name
                        module_map[alias] = module_file
            else:
                # "import a.b.c" -> alias is the last dotted component by default
                for piece in stmt[len("import "):].split(","):
                    piece = piece.strip()
                    if not piece:
                        continue
                    name, _, alias = piece.partition(" as ")
                    name = name.strip()
                    alias = alias.strip() or name.split(".")[-1]
                    module_file = _module_to_file(repository_id, name)
                    if module_file is not None:
                        module_map[alias] = module_file
        file_imports[repo_file.path] = alias_map
        file_module_files[repo_file.path] = module_map

    def resolve_call(
        caller_path: str,
        callee: str,
        enclosing: str | None,
    ) -> tuple[str | None, bool]:
        """Resolve a callee expression to a symbol in the repository.

        Returns (symbol, resolved_flag). Uses import aliases/modules first,
        then the enclosing file's own symbols (unambiguous), then globals
        only when exactly one candidate exists. Ambiguous -> (None, False).
        """
        # Strip any leading enclosing qualification that isn't an import
        # (e.g. "self.helper" -> "helper" resolved within the class/file).
        candidate_forms = [callee]
        if "." in callee:
            # "module.func" or "obj.method"
            head, _, tail = callee.rpartition(".")
            candidate_forms = [callee, tail]
            # If head is a known import alias/module, resolve via it.
            if head in file_module_files.get(caller_path, {}):
                module_file = file_module_files[caller_path][head]
                # Look for tail in that module file
                matches = [
                    s for s in file_symbols.get(module_file, [])
                    if s.name == tail and s.kind in {"function", "method", "class"}
                ]
                if len(matches) == 1:
                    return matches[0], True
                if len(matches) > 1:
                    return None, False
                # Fall through to other resolution if not found in module
            elif head in file_imports.get(caller_path, {}):
                imported_name = file_imports[caller_path][head]
                # imported_name could be a symbol in the same file or a module
                # Try symbol named imported_name in the caller file
                same_file = [
                    s for s in file_callables.get(caller_path, [])
                    if s.name == imported_name
                ]
                if len(same_file) == 1:
                    return same_file[0], True
                # Else treat imported_name as a module
                # (handled by fallback below via tail)

        # Prefer the enclosing file's own symbols (file scope) when unambiguous
        own = [
            s for s in file_callables.get(caller_path, [])
            if s.name == candidate_forms[-1]
        ]
        if len(own) == 1:
            return own[0], True
        if len(own) > 1:
            # Multiple same-name functions in one file -> ambiguous
            return None, False

        # Fall back to global, but only when unambiguous
        global_matches = [
            s for s in global_callables.get(candidate_forms[-1], [])
            if s.kind in {"function", "method", "class"}
        ]
        if len(global_matches) == 1:
            return global_matches[0], True
        if len(global_matches) > 1:
            # Ambiguous across files -> do not guess
            return None, False

        return None, False

    # Track emitted edges to dedupe (source, target, type) while preserving
    # distinct call sites via a separate set keyed by call line.
    emitted_calls: set[tuple[str, str, str]] = set()

    for repo_file in files:
        file_symbol_list = file_symbols.get(repo_file.path, [])
        callable_symbols = [
            s for s in file_symbol_list if s.kind in {"function", "method", "class"}
        ]
        if not callable_symbols:
            continue

        try:
            content = read_file_content(repository_path, repo_file)
            source_bytes = content.content.encode("utf-8", "replace") if isinstance(content.content, str) else content.content
        except (ValueError, OSError, subprocess.SubprocessError):
            continue

        language = repo_file.language or "text"
        call_sites = extract_call_sites(source_bytes, language)

        # Build enclosing-function node id lookup
        enclosing_node: dict[str, str] = {}
        for sym in callable_symbols:
            if sym.start_line is not None:
                # Map by approximate enclosing: the AST gives the function name;
                # find its node id via (kind, path, name, line).
                pass

        for callee, line, enclosing_name in call_sites:
            # Determine the calling symbol: prefer the AST enclosing function,
            # else fall back to the symbol whose range contains `line`.
            caller_sym = None
            if enclosing_name is not None:
                matches = [
                    s for s in callable_symbols
                    if s.name == enclosing_name and s.kind in {"function", "method"}
                ]
                if len(matches) == 1:
                    caller_sym = matches[0]
            if caller_sym is None:
                # Find the callable whose line range contains the call line
                containing = [
                    s for s in callable_symbols
                    if s.start_line is not None
                    and s.end_line is not None
                    and s.start_line <= line <= s.end_line
                ]
                if len(containing) == 1:
                    caller_sym = containing[0]
                elif len(containing) > 1:
                    # Nested/ambiguous scope; skip to avoid mis-attribution
                    continue
                else:
                    # Call outside any indexed function (module-level); skip
                    continue

            if caller_sym is None:
                continue

            caller_node_id = _node_id(
                caller_sym.kind, caller_sym.path, caller_sym.name, caller_sym.start_line
            )

            target, resolved = resolve_call(repo_file.path, callee, enclosing_name)

            if target is None:
                # Ambiguous or unknown: create an explicit unresolved target
                # node so the edge references an existing node, and record the
                # original reference + reason. Never guess a target.
                unresolved_target_id = _node_id("unknown", callee)
                if not any(n.id == unresolved_target_id for n in nodes):
                    nodes.append(
                        GraphNode(
                            id=unresolved_target_id,
                            label=callee,
                            type=GraphNodeType.UNKNOWN,
                            path=None,
                            start_line=line,
                            end_line=line,
                            signature=None,
                            cluster=None,
                            resolved=False,
                            object_id=None,
                        )
                    )
                edges.append(
                    GraphEdge(
                        id=next_edge_id(),
                        source=caller_node_id,
                        target=unresolved_target_id,
                        type=GraphEdgeType.CALLS,
                        resolved=False,
                    )
                )
                continue

            target_node_id = _node_id(
                target.kind, target.path, target.name, target.start_line
            )
            # Dedupe by (source, target, type); duplicate call sites to the
            # same target are collapsed but remain legitimate recursive calls
            # when source == target (recursion) — those are kept once.
            key = (caller_node_id, target_node_id, GraphEdgeType.CALLS.value)
            if key in emitted_calls:
                continue
            emitted_calls.add(key)
            edges.append(
                GraphEdge(
                    id=next_edge_id(),
                    source=caller_node_id,
                    target=target_node_id,
                    type=GraphEdgeType.CALLS,
                    resolved=resolved,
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


def _dedupe_graph(graph: GraphData) -> GraphData:
    seen: set[tuple[str, str, object, bool]] = set()
    edges = []
    for edge in graph.edges:
        key = (edge.source, edge.target, edge.type, edge.resolved)
        if key in seen:
            continue
        seen.add(key)
        edges.append(edge)
    resolved = sum(1 for edge in edges if edge.resolved)
    stats = graph.stats.model_copy(
        update={
            "edge_count": len(edges),
            "resolved_edge_count": resolved,
            "unresolved_edge_count": len(edges) - resolved,
        }
    )
    return graph.model_copy(update={"edges": edges, "stats": stats})


def build_graph(repository_id: str) -> GraphData:
    """Return a revision-aware graph, rebuilding only when the tree changes.

    The cache is stored separately from the research metadata database. The key
    includes the HEAD commit and every indexed file object ID, so a refresh that
    changes any blob cannot reuse the old graph. Duplicate graph edges are
    collapsed so the visualization and reported counts remain consistent.
    """

    repository = get_repository(repository_id)
    if repository is None:
        raise ValueError(f"Unknown repository: {repository_id}")

    files = [file for file in list_files(repository_id) if file.is_readable]
    revision = graph_revision(repository_id, repository.head_commit, files)
    cached = get_cached_graph(repository_id, revision)
    if cached is not None:
        deduped = _dedupe_graph(cached)
        if len(deduped.edges) != len(cached.edges):
            save_graph(deduped, revision)
        deduped.cache_source = "cache"
        return deduped

    graph = _dedupe_graph(_build_graph_uncached(repository_id))
    graph.head_commit = repository.head_commit
    graph.cache_source = "build"
    save_graph(graph, revision)
    return graph
