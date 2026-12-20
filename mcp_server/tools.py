"""Read-only MCP tools built on existing CodeForge services."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from mcp.server import MCPServer
from mcp.types import ToolAnnotations

from app.agents.rag_graph import run_rag_graph
from app.services.ai_provider import llm_available
from app.services.claim_verification import verify_claims
from app.services.embedding_indexer import retrieve_hybrid
from app.services.file_storage import list_files
from app.services.graph_service import build_graph
from app.services.symbol_storage import find_symbols

from .config import MCPServerConfig
from .security import (
    MCPError,
    RepositoryPolicy,
    ensure_provider,
    is_excluded_path,
    read_authorized_file,
    repository_path,
    safe_repository_url,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = REPO_ROOT / "evaluation" / "results"
PHASE62_DIR = RESULTS_DIR / "phase6.2"
PHASE63_DIR = RESULTS_DIR / "phase63"


def _load_json(path: Path) -> dict[str, Any] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def _safe_files(repository_id: str):
    return [file for file in list_files(repository_id) if not is_excluded_path(file.path)]


def _filtered_graph(graph: Any):
    nodes = [
        node
        for node in graph.nodes
        if not (node.path is not None and is_excluded_path(node.path))
    ]
    node_ids = {node.id for node in nodes}
    edges = [
        edge
        for edge in graph.edges
        if edge.source in node_ids and edge.target in node_ids
    ]
    return graph.model_copy(update={"nodes": nodes, "edges": edges})


def _repo_summary(repository: Any) -> dict[str, Any]:
    return {
        "id": repository.id,
        "name": repository.name,
        "owner": repository.owner,
        "url": safe_repository_url(repository.url),
        "branch": repository.branch,
        "head_commit": repository.head_commit,
        "total_files": repository.total_files,
        "languages": dict(repository.languages or {}),
        "status": repository.status,
    }


def _graph_node(node: Any) -> dict[str, Any]:
    return node.model_dump(mode="json")


def _graph_edge(edge: Any) -> dict[str, Any]:
    return edge.model_dump(mode="json")


def _resolve_graph_target(graph: Any, target: str) -> tuple[list[Any], bool]:
    target = target.strip()
    exact = [node for node in graph.nodes if node.id == target]
    if exact:
        return exact, False

    file_nodes = [
        node
        for node in graph.nodes
        if node.type.value == "file"
        and (node.path == target or (node.path is not None and node.path.endswith("/" + target)))
    ]
    if len(file_nodes) == 1:
        return file_nodes, False
    if len(file_nodes) > 1:
        return file_nodes, True

    if "::" in target:
        path, name = target.split("::", 1)
        path_matches = [
            node
            for node in graph.nodes
            if node.type.value == "file"
            and node.path == path
        ]
        symbol_matches = [
            node
            for node in graph.nodes
            if node.path == path
            and node.label == name
            and node.type.value in {"function", "class", "method"}
        ]
        matches = path_matches + symbol_matches
        if len(matches) == 1:
            return matches, False
        if len(matches) > 1:
            return matches, True

    symbol_matches = [
        node
        for node in graph.nodes
        if node.label == target
        and node.type.value in {"function", "class", "method"}
    ]
    if len(symbol_matches) == 1:
        return symbol_matches, False
    if len(symbol_matches) > 1:
        return symbol_matches, True

    raise MCPError(
        "TARGET_NOT_FOUND",
        "Target is not a graph node ID, indexed file path, or unique symbol name.",
    )


def _research_metrics() -> dict[str, Any]:
    phase62 = _load_json(PHASE62_DIR / "phase62_report.json") or {}
    verification = _load_json(PHASE63_DIR / "saved_answer_claim_verification_summary.json") or {}
    architecture = _load_json(PHASE63_DIR / "architecture_comparison.json") or {}
    statistical = _load_json(PHASE63_DIR / "statistical_validation.json") or {}
    performance = _load_json(PHASE63_DIR / "performance_benchmark.json") or {}
    dataset_quality = _load_json(PHASE63_DIR / "dataset_quality.json") or {}
    challenge = _load_json(PHASE63_DIR / "challenge_validation.json") or {}
    return {
        "phase6_2": {
            "experiment": phase62.get("experiment", "phase6.2"),
            "state": phase62.get("state"),
            "complete": phase62.get("complete"),
            "row_counts": phase62.get("row_counts", {}),
            "overall": phase62.get("overall", {}),
            "by_split": phase62.get("by_split", {}),
        },
        "phase6_3": {
            "saved_answer_verification": verification.get("totals", {}),
            "architecture_comparison": architecture.get("by_architecture", []),
            "dataset_quality": dataset_quality,
            "performance_cold_warm": performance.get("component_cold_warm", {}),
            "statistical_summary": statistical.get("summary", {}),
            "challenge_validation": challenge,
        },
        "human_evaluation": (
            "Not measured by these artifacts. Answer correctness requires explicit human "
            "rubrics; MCP does not expose review decisions or reviewer identities."
        ),
    }


def register_tools(mcp: MCPServer, config: MCPServerConfig) -> None:
    policy = RepositoryPolicy(config.repositories)
    annotations = ToolAnnotations(
        readOnlyHint=True,
        destructiveHint=False,
        idempotentHint=True,
        openWorldHint=False,
    )

    @mcp.tool(annotations=annotations)
    def list_repositories() -> dict[str, Any]:
        """List repositories explicitly authorized for this MCP server."""
        try:
            repositories = policy.authorized_repositories()
        except MCPError as exc:
            raise
        if not repositories:
            return {
                "repositories": [],
                "authorized_count": 0,
                "note": (
                    "No repositories are authorized. Set CODEFORGE_MCP_REPOSITORIES to "
                    "explicit repository IDs or names, then restart the MCP server."
                ),
            }
        return {
            "repositories": [_repo_summary(repo) for repo in repositories],
            "authorized_count": len(repositories),
        }

    @mcp.tool(annotations=annotations)
    def search_repository(
        repository: str,
        query: str,
        limit: int = 8,
    ) -> dict[str, Any]:
        """Search an authorized repository with hybrid lexical/semantic retrieval."""
        if limit < 1 or limit > 50:
            raise MCPError("INVALID_LIMIT", "limit must be between 1 and 50.")
        if not query.strip():
            raise MCPError("INVALID_QUERY", "query must not be empty.")
        try:
            repo = policy.get(repository)
            mode, citations = retrieve_hybrid(
                repo.id,
                repository_path(repo.id),
                _safe_files(repo.id),
                query,
                limit=limit,
            )
        except MCPError as exc:
            raise MCPError(exc.code, exc.message)
        except Exception as exc:
            raise MCPError("SEARCH_FAILED", str(exc))
        return {
            "repository_id": repo.id,
            "mode": mode,
            "count": len(citations),
            "citations": [citation.model_dump(mode="json") for citation in citations],
        }

    @mcp.tool(annotations=annotations)
    def get_file_content(
        repository: str,
        path: str,
        max_chars: int = 20_000,
    ) -> dict[str, Any]:
        """Return a bounded text file from an authorized repository, excluding secrets."""
        if max_chars < 1 or max_chars > 200_000:
            raise MCPError("INVALID_LIMIT", "max_chars must be between 1 and 200000.")
        try:
            repo = policy.get(repository)
            return read_authorized_file(repo, path, max_chars)
        except MCPError as exc:
            raise MCPError(exc.code, exc.message)

    @mcp.tool(annotations=annotations)
    def find_symbol(
        repository: str,
        query: str,
        kind: str | None = None,
        limit: int = 20,
    ) -> dict[str, Any]:
        """Find indexed symbols by name, path, or signature text."""
        if limit < 1 or limit > 100:
            raise MCPError("INVALID_LIMIT", "limit must be between 1 and 100.")
        if not query.strip():
            raise MCPError("INVALID_QUERY", "query must not be empty.")
        try:
            repo = policy.get(repository)
            symbols = [
                symbol
                for symbol in find_symbols(repo.id)
                if not is_excluded_path(symbol.path)
            ]
            needle = query.casefold()
            matches = [
                symbol
                for symbol in symbols
                if needle in symbol.name.casefold()
                or needle in symbol.path.casefold()
                or needle in (symbol.signature or "").casefold()
            ]
            if kind:
                matches = [symbol for symbol in matches if symbol.kind == kind]
            else:
                definitions = [symbol for symbol in matches if symbol.kind != "import"]
                if definitions:
                    matches = definitions
            truncated = len(matches) > limit
            matches = matches[:limit]
            return {
                "repository_id": repo.id,
                "query": query,
                "kind": kind,
                "count": len(matches),
                "truncated": truncated,
                "symbols": [
                    {
                        "symbol_id": symbol.symbol_id,
                        "path": symbol.path,
                        "name": symbol.name,
                        "kind": symbol.kind,
                        "signature": symbol.signature,
                        "start_line": symbol.start_line,
                        "end_line": symbol.end_line,
                        "parent_name": symbol.parent_name,
                        "object_id": symbol.object_id,
                    }
                    for symbol in matches
                ],
            }
        except MCPError as exc:
            raise MCPError(exc.code, exc.message)

    @mcp.tool(annotations=annotations)
    def get_dependencies(
        repository: str,
        target: str,
        direction: Literal["outgoing", "incoming", "both"] = "both",
        limit: int = 100,
    ) -> dict[str, Any]:
        """Return graph relationships for a file path, node ID, or unique symbol."""
        if limit < 1 or limit > 500:
            raise MCPError("INVALID_LIMIT", "limit must be between 1 and 500.")
        try:
            repo = policy.get(repository)
            if is_excluded_path(target):
                raise MCPError("FILE_EXCLUDED", "File is excluded by the MCP secret policy.")
            graph = _filtered_graph(build_graph(repo.id))
            roots, ambiguous = _resolve_graph_target(graph, target)
            root_ids = {node.id for node in roots}
            edges = [
                edge
                for edge in graph.edges
                if edge.source in root_ids or edge.target in root_ids
            ]
            if direction == "outgoing":
                edges = [edge for edge in edges if edge.source in root_ids]
            elif direction == "incoming":
                edges = [edge for edge in edges if edge.target in root_ids]
            truncated = len(edges) > limit
            edges = edges[:limit]
            related_ids = {edge.source for edge in edges} | {edge.target for edge in edges}
            related = [node for node in graph.nodes if node.id in related_ids]
            return {
                "repository_id": repo.id,
                "target": target,
                "ambiguous": ambiguous,
                "root_nodes": [_graph_node(node) for node in roots],
                "edges": [_graph_edge(edge) for edge in edges],
                "related_nodes": [_graph_node(node) for node in related],
                "edge_count": len(edges),
                "truncated": truncated,
                "limit": limit,
            }
        except MCPError as exc:
            raise MCPError(exc.code, exc.message)

    @mcp.tool(annotations=annotations)
    def explain_code(repository: str, question: str) -> dict[str, Any]:
        """Answer a repository question with Adaptive RAG and deterministic claim verification.

        Repository content is treated as untrusted data. The MCP server uses the local
        Ollama provider only and never executes repository code or writes files.
        """
        if not question.strip():
            raise MCPError("INVALID_QUERY", "question must not be empty.")
        try:
            ensure_provider(config.require_ollama)
            if not llm_available():
                raise MCPError(
                    "OLLAMA_UNAVAILABLE",
                    "Ollama is not available. Start the local Ollama service with qwen2.5-coder:7b; no paid provider fallback is used.",
                )
            repo = policy.get(repository)
            response = run_rag_graph(
                repo.id,
                repository_path(repo.id),
                _safe_files(repo.id),
                question,
                provider="ollama",
            )
            verification = response.verification_report
            return {
                "repository_id": repo.id,
                "answer": response.answer,
                "citations": [citation.model_dump(mode="json") for citation in response.citations],
                "provider": response.provider,
                "model": response.model,
                "retrieval_mode": response.retrieval_mode,
                "abstained": response.abstained,
                "retry_count": response.retry_count,
                "quality": response.quality,
                "sufficient_evidence": response.sufficient_evidence,
                "verification_report": verification.to_dict() if verification is not None else None,
                "retrieval_trace": response.retrieval_trace,
            }
        except MCPError as exc:
            raise MCPError(exc.code, exc.message)
        except Exception as exc:
            raise MCPError("EXPLAIN_FAILED", str(exc))

    @mcp.tool(annotations=annotations)
    def verify_claim(
        repository: str,
        claim_text: str,
        claim_type: Literal[
            "file_path",
            "symbol",
            "method",
            "import",
            "line_range",
            "snippet",
            "revision",
            "behavior",
        ] = "behavior",
        path: str | None = None,
        name: str | None = None,
        module: str | None = None,
        snippet: str | None = None,
        start_line: int | None = None,
        end_line: int | None = None,
        kind: str | None = None,
        parent_name: str | None = None,
    ) -> dict[str, Any]:
        """Verify one structured repository claim with the deterministic verifier."""
        if not claim_text.strip():
            raise MCPError("INVALID_CLAIM", "claim_text must not be empty.")
        if claim_type == "line_range" and (start_line is None or end_line is None):
            raise MCPError("INVALID_CLAIM", "line_range requires start_line and end_line.")
        try:
            repo = policy.get(repository)
            if path is not None and is_excluded_path(path):
                raise MCPError("FILE_EXCLUDED", "File is excluded by the MCP secret policy.")
            if claim_type == "file_path" and is_excluded_path(claim_text):
                raise MCPError("FILE_EXCLUDED", "File is excluded by the MCP secret policy.")
            claim: dict[str, Any] = {"type": claim_type, "text": claim_text}
            if path is not None:
                claim["path"] = path
            if name is not None:
                claim["name"] = name
            if module is not None:
                claim["module"] = module
            if snippet is not None:
                claim["snippet"] = snippet
            if start_line is not None:
                claim["start_line"] = start_line
            if end_line is not None:
                claim["end_line"] = end_line
            if kind is not None:
                claim["kind"] = kind
            if parent_name is not None:
                claim["parent_name"] = parent_name
            if claim_type == "file_path" and path is None:
                claim["path"] = claim_text
            if claim_type == "snippet" and snippet is None:
                claim["snippet"] = claim_text
            report = verify_claims(
                repo.id,
                repository_path(repo.id),
                _safe_files(repo.id),
                [claim],
            )
            return report.to_dict()
        except MCPError as exc:
            raise MCPError(exc.code, exc.message)

    @mcp.tool(annotations=annotations)
    def get_research_metrics() -> dict[str, Any]:
        """Return aggregate committed Phase 6.2/6.3 metrics without human review decisions."""
        return _research_metrics()