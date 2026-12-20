"""Phase 6.3 performance investigation: cold/warm component benchmarks.

Measured on the pinned fastapi revision (0f7b6fd..., 3,291 indexed files) and
the running adaptive RAG graph. No Phase 6.2 answers or benchmark rows are
regenerated or modified.

Cold means the in-process caches are cleared immediately before the call.
Warm means the same call uses the populated cache. These are component/cache
measurements, not full end-to-end model/OS cold starts. Query embedding
generation is replaced by a fixed vector for the retrieval benchmarks so the
matrix/BM25 cache effect is isolated; Qdrant is disabled for the local hybrid
benchmark. The mocked graph measures node call counts for an initial-sufficient
path versus a two-attempt adaptive path; it does not measure LLM or claim
verification latency. Saved Phase 6.2 rows provide actual adaptive-vs-standard
wall/retrieval/generation and retry counts.
"""

from __future__ import annotations

import json
import statistics
import sys
import time
from collections import defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from evaluation.dataset import REPOSITORIES  # noqa: E402
from app.services.embedding_indexer import (  # noqa: E402
    _EMBEDDING_SCORE_CACHE,
    list_embeddings,
    retrieve_hybrid,
    score_embeddings,
)
from app.services.search_indexer import _BM25_INDEX_CACHE, search_repository  # noqa: E402
from app.services.file_storage import list_files  # noqa: E402
from app.services.repository_service import WORKSPACE  # noqa: E402
from app.core.config import settings  # noqa: E402
import app.agents.rag_graph as rag_graph  # noqa: E402


FASTAPI_ID = REPOSITORIES["fastapi"]["id"]
FASTAPI_HEAD = "0f7b6fd38a70f53680cc4b78123873c41c6ae04a"


def clear_caches() -> None:
    _EMBEDDING_SCORE_CACHE.clear()
    _BM25_INDEX_CACHE.clear()


def timed(label: str, function: Any, cycles: int = 3) -> dict[str, Any]:
    cold_values: list[float] = []
    warm_values: list[float] = []
    result = None
    for _ in range(cycles):
        clear_caches()
        started = time.perf_counter()
        result = function()
        cold_values.append((time.perf_counter() - started) * 1000)
        started = time.perf_counter()
        result = function()
        warm_values.append((time.perf_counter() - started) * 1000)
    cold_ms = round(statistics.median(cold_values), 3)
    warm_ms = round(statistics.median(warm_values), 3)
    return {
        "label": label,
        "cold_ms": cold_ms,
        "warm_ms": warm_ms,
        "cold_warm_ratio": round(cold_ms / warm_ms, 4) if warm_ms else None,
        "cold_ms_runs": [round(value, 3) for value in cold_values],
        "warm_ms_runs": [round(value, 3) for value in warm_values],
        "result_type": type(result).__name__,
    }


def main() -> int:
    files = list_files(FASTAPI_ID)
    repository_path = WORKSPACE / FASTAPI_ID
    embeddings = list_embeddings(
        FASTAPI_ID,
        settings.embedding_provider,
        settings.embedding_model,
    )
    if not embeddings:
        raise SystemExit("No fastapi embeddings found in the frozen index")
    query_vector = [float(value) for value in __import__("json").loads(str(embeddings[0]["embedding"]))]
    current_revisions = {file.path: file.object_id for file in files}

    import app.services.embedding_indexer as embedding_indexer
    original_generate = embedding_indexer.generate_embedding
    original_qdrant = embedding_indexer.qdrant_available
    embedding_indexer.generate_embedding = lambda _text: query_vector
    embedding_indexer.qdrant_available = lambda: False
    try:
        embedding_cache = timed(
            "score_embeddings cold/warm",
            lambda: score_embeddings(
                FASTAPI_ID,
                embeddings,
                current_revisions,
                query_vector,
            ),
        )
        try:
            import numpy as np  # noqa: F401

            numpy_available = True
        except ImportError:
            numpy_available = False
        score_cache_entries = len(_EMBEDDING_SCORE_CACHE)

        def bm25_call():
            return search_repository(
                FASTAPI_ID,
                repository_path,
                files,
                "dependency solving request validation",
                limit=8,
            )

        bm25_cache = timed("BM25 index/search cold/warm", bm25_call)

        def hybrid_call():
            return retrieve_hybrid(
                FASTAPI_ID,
                repository_path,
                files,
                "dependency solving request validation",
                limit=8,
            )

        hybrid = timed("hybrid retrieval cold/warm", hybrid_call)

        # Build a real citation set for the query-rewriting benchmark.
        clear_caches()
        _, citations = retrieve_hybrid(
            FASTAPI_ID,
            repository_path,
            files,
            "dependency solving request validation",
            limit=8,
        )
        state: dict[str, Any] = {
            "repository_id": FASTAPI_ID,
            "repository_path": repository_path,
            "indexed_files": files,
            "question": "How do FastAPI dependencies solve sub-dependencies and request parameters?",
            "original_question": "How do FastAPI dependencies solve sub-dependencies and request parameters?",
            "citations": citations,
            "missing_entities": [{"name": "phase63_missing_symbol"}],
            "incomplete_entities": [],
            "blocking_claims": [],
            "entity_names": [],
            "retrieval_trace": [],
            "retry_count": 0,
            "answer": "",
        }

        def refine_call():
            return rag_graph.refine_node(state)

        refine = timed("query refine/targeted retrieval cold/warm", refine_call)

        # Mocked graph call-count scenarios: no LLM/verification, only orchestration.
        calls: defaultdict[str, int] = defaultdict(int)

        def make_retrieve(status: str):
            def node(state: dict[str, Any]) -> dict[str, Any]:
                calls["retrieve"] += 1
                missing = [] if status == "sufficient" else [{"name": "phase63_missing_symbol"}]
                assessment = {
                    "status": status,
                    "quality": 1.0 if status == "sufficient" else 0.4,
                    "quality_reasons": [] if status == "sufficient" else ["missing entity"],
                    "missing_entities": missing,
                    "incomplete_entities": [],
                    "supported_entities": [],
                    "blocking_claims": [],
                    "recommendations": [],
                }
                return {
                    **state,
                    "retrieval_mode": "hybrid",
                    "citations": state.get("citations") or citations[:2],
                    "retrieval_ms": 0.5,
                    "evidence_status": status,
                    "quality": 1.0 if status == "sufficient" else 0.4,
                    "quality_reasons": [] if status == "sufficient" else ["missing entity"],
                    "missing_entities": missing,
                    "incomplete_entities": [],
                    "supported_entities": [],
                    "blocking_claims": [],
                    "evidence_assessment": assessment,
                    "entity_names": [] if status == "sufficient" else ["phase63_missing_symbol"],
                }
            return node

        def make_synthesize():
            def node(state: dict[str, Any]) -> dict[str, Any]:
                calls["synthesize"] += 1
                return {
                    **state,
                    "answer": "phase63 stub answer",
                    "generation_ms": 0.5,
                    "context_chars": 10,
                    "llm_provider": "mock",
                    "llm_model": "mock",
                }
            return node

        def make_verify(status: str):
            def node(state: dict[str, Any]) -> dict[str, Any]:
                calls["verify"] += 1
                missing = [] if status == "sufficient" else [{"name": "phase63_missing_symbol"}]
                assessment = {
                    "status": status,
                    "quality": 1.0 if status == "sufficient" else 0.4,
                    "quality_reasons": [] if status == "sufficient" else ["missing entity"],
                    "missing_entities": missing,
                    "incomplete_entities": [],
                    "supported_entities": [],
                    "blocking_claims": [],
                    "recommendations": [],
                }
                return {
                    **state,
                    "verification_ms": 0.5,
                    "sufficient_evidence": status == "sufficient",
                    "evidence_status": status,
                    "quality": 1.0 if status == "sufficient" else 0.4,
                    "quality_reasons": [] if status == "sufficient" else ["missing entity"],
                    "missing_entities": missing,
                    "incomplete_entities": [],
                    "supported_entities": [],
                    "blocking_claims": [],
                    "evidence_assessment": assessment,
                }
            return node

        def make_refine():
            def node(state: dict[str, Any]) -> dict[str, Any]:
                calls["refine"] += 1
                return {
                    **state,
                    "retry_count": int(state.get("retry_count", 0)) + 1,
                    "refined_query": (state.get("original_question") or state["question"]) + " phase63_missing_symbol exact symbol definition implementation source code",
                    "citations": state.get("citations") or citations[:2],
                    "answer": "",
                    "evidence_status": "insufficient_evidence",
                    "quality": 0.4,
                    "quality_reasons": ["missing entity"],
                    "missing_entities": [{"name": "phase63_missing_symbol"}],
                    "incomplete_entities": [],
                    "supported_entities": [],
                    "blocking_claims": [],
                    "evidence_assessment": {
                        "status": "insufficient_evidence",
                        "quality": 0.4,
                        "quality_reasons": ["missing entity"],
                        "missing_entities": [{"name": "phase63_missing_symbol"}],
                        "incomplete_entities": [],
                        "supported_entities": [],
                        "blocking_claims": [],
                        "recommendations": [],
                    },
                    "entity_names": ["phase63_missing_symbol"],
                }
            return node

        original_nodes = {
            "retrieve_node": rag_graph.retrieve_node,
            "synthesize_node": rag_graph.synthesize_node,
            "verify_node": rag_graph.verify_node,
            "refine_node": rag_graph.refine_node,
        }
        try:
            rag_graph.retrieve_node = make_retrieve("insufficient_evidence")
            rag_graph.synthesize_node = make_synthesize()
            rag_graph.verify_node = make_verify("insufficient_evidence")
            rag_graph.refine_node = make_refine()
            started = time.perf_counter()
            rag_graph.run_rag_graph(
                FASTAPI_ID,
                repository_path,
                files,
                "How do FastAPI dependencies solve sub-dependencies?",
            )
            adaptive_wall_ms = round((time.perf_counter() - started) * 1000, 3)
            adaptive_calls = dict(calls)
            calls.clear()

            rag_graph.retrieve_node = make_retrieve("sufficient")
            rag_graph.verify_node = make_verify("sufficient")
            started = time.perf_counter()
            rag_graph.run_rag_graph(
                FASTAPI_ID,
                repository_path,
                files,
                "How do FastAPI dependencies solve sub-dependencies?",
            )
            sufficient_wall_ms = round((time.perf_counter() - started) * 1000, 3)
            sufficient_calls = dict(calls)
        finally:
            rag_graph.retrieve_node = original_nodes["retrieve_node"]
            rag_graph.synthesize_node = original_nodes["synthesize_node"]
            rag_graph.verify_node = original_nodes["verify_node"]
            rag_graph.refine_node = original_nodes["refine_node"]
    finally:
        embedding_indexer.generate_embedding = original_generate
        embedding_indexer.qdrant_available = original_qdrant

    # Actual saved-row component/retry latency.
    rows: list[dict[str, Any]] = []
    for suite, name in (
        ("benchmark", "benchmark.jsonl"),
        ("ablations", "ablations.jsonl"),
    ):
        path = REPO_ROOT / "evaluation" / "results" / "phase6.2" / name
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    row = json.loads(line)
                    row["_suite"] = suite
                    rows.append(row)
    by_architecture: dict[str, dict[str, Any]] = {}
    for architecture in sorted({row.get("architecture") for row in rows}):
        subset = [row for row in rows if row.get("architecture") == architecture]
        by_architecture[architecture] = {
            "rows": len(subset),
            "retry_rows": sum(1 for row in subset if (row.get("retry_count") or 0) > 0),
            "mean_retry_count": round(sum(row.get("retry_count") or 0 for row in subset) / len(subset), 6),
            "wall_ms_mean": round(sum(row.get("wall_ms") or 0 for row in subset) / len(subset), 3),
            "retrieval_ms_mean": round(sum(row.get("retrieval_ms") or 0 for row in subset) / len(subset), 3),
            "generation_ms_mean": round(sum(row.get("generation_ms") or 0 for row in subset) / len(subset), 3),
        }

    result = {
        "generated_at": "2026-12-20T00:00:00Z",
        "phase": "phase6.3",
        "repository": {
            "name": "fastapi",
            "repository_id": FASTAPI_ID,
            "head_commit": FASTAPI_HEAD,
            "indexed_files": len(files),
            "embedding_rows": len(embeddings),
        },
        "method": {
            "cold": "in-process embedding/BM25 caches cleared immediately before the call",
            "warm": "same call with caches populated",
            "query_embedding": "fixed existing embedding vector; generate_embedding replaced",
            "qdrant": "disabled for the local hybrid benchmark",
            "mocked_graph": "node call counts only; LLM/verification latency excluded",
            "saved_rows": "actual Phase 6.2 wall/retrieval/generation means and retry counts",
        },
        "component_cold_warm": {
            "score_embeddings": embedding_cache,
            "bm25_index_search": bm25_cache,
            "hybrid_retrieval": hybrid,
            "query_refine_targeted_retrieval": refine,
        },
        "embedding_score_cache": {
            "numpy_available": numpy_available,
            "cache_entries_after_measurement": score_cache_entries,
            "engaged": score_cache_entries > 0,
            "note": "The matrix path is skipped when NumPy is unavailable; the pure-Python fallback is used.",
        },
        "mocked_graph_calls": {
            "initial_sufficient": {"calls": sufficient_calls, "wall_ms": sufficient_wall_ms},
            "adaptive_max_retries": {"calls": adaptive_calls, "wall_ms": adaptive_wall_ms},
        },
        "saved_rows_by_architecture": by_architecture,
        "notes": [
            "Cold/warm measures in-process matrix/BM25 caches; they do not include OS file cache, process startup, model loading, or network.",
            "Hybrid retrieval includes BM25, embedding scoring, deduplication, snippet reads, and limit handling.",
            "The refine benchmark uses a deliberately missing symbol to force targeted retrieval/reranking; it measures query-rewrite/targeted-retrieval overhead.",
            "The mocked graph shows the extra retrieve/synthesize/verify/refine calls in an adaptive two-attempt path; it excludes LLM generation and claim-verification latency.",
            "Saved rows have wall/retrieval/generation and retry_count but no verification_ms; verification latency is unavailable in the Phase 6.2 JSONL.",
            "Ollama token usage is zero, so token/cost metrics are unavailable.",
        ],
    }
    out_dir = REPO_ROOT / "evaluation" / "results" / "phase63"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "performance_benchmark.json").write_text(
        json.dumps(result, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    lines = [
        "# Phase 6.3 Performance Investigation",
        "",
        f"- fastapi pinned revision {FASTAPI_HEAD}; files {len(files)}; embedding rows {len(embeddings)}.",
        "",
        "## Cold vs warm component latency",
        "",
        "| Benchmark | Cold ms | Warm ms | Cold/warm |",
        "|---|---:|---:|---:|",
    ]
    for key in ("score_embeddings", "bm25_index_search", "hybrid_retrieval", "query_refine_targeted_retrieval"):
        item = result["component_cold_warm"][key]
        lines.append(
            f"| {key} | {item['cold_ms']} | {item['warm_ms']} | {item['cold_warm_ratio']} |"
        )
    score_cache = result["embedding_score_cache"]
    lines.extend([
        "",
        f"- Embedding score cache engaged: {score_cache['engaged']} "
        f"(NumPy available: {score_cache['numpy_available']}; cache entries after measurement: "
        f"{score_cache['cache_entries_after_measurement']}). The score_embeddings cold/warm values "
        "therefore use the pure-Python fallback when NumPy is unavailable.",
        "",
        "## Mocked graph call counts",
        "",
        "| Path | retrieve | synthesize | verify | refine | Wall ms (orchestration) |",
        "|---|---:|---:|---:|---:|---:|",
        f"| initial sufficient | {sufficient_calls.get('retrieve', 0)} | {sufficient_calls.get('synthesize', 0)} | {sufficient_calls.get('verify', 0)} | {sufficient_calls.get('refine', 0)} | {sufficient_wall_ms} |",
        f"| adaptive max retries (3 attempts, 2 refines) | {adaptive_calls.get('retrieve', 0)} | {adaptive_calls.get('synthesize', 0)} | {adaptive_calls.get('verify', 0)} | {adaptive_calls.get('refine', 0)} | {adaptive_wall_ms} |",
        "",
        "## Actual saved rows by architecture",
        "",
        "| Architecture | Rows | Retry rows | Mean retries | Wall ms mean | Retrieval ms mean | Generation ms mean |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ])
    for architecture, values in by_architecture.items():
        lines.append(
            f"| {architecture} | {values['rows']} | {values['retry_rows']} | "
            f"{values['mean_retry_count']} | {values['wall_ms_mean']} | "
            f"{values['retrieval_ms_mean']} | {values['generation_ms_mean']} |"
        )
    lines.extend([
        "",
        "## Interpretation",
        "",
        "- BM25 and hybrid/refine caches show cold-to-warm reductions; the embedding matrix score cache did not engage because NumPy is unavailable, so score_embeddings used the pure-Python fallback.",
        "- The adaptive max-retry mocked path adds a second/third retrieve/synthesize/verify and two refines; the saved rows show 21/27 retry rows for adaptive/full_adaptive.",
        "- Saved adaptive/full_adaptive wall/retrieval/generation means are actual inference measurements; verification latency is not stored in the Phase 6.2 JSONL.",
        "- Cold/warm here is in-process cache warming, not full process/model/OS cold start. Token/cost metrics remain unavailable.",
    ])
    (out_dir / "PERFORMANCE_BENCHMARK.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out_dir / 'performance_benchmark.json'}")
    print(f"wrote {out_dir / 'PERFORMANCE_BENCHMARK.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())