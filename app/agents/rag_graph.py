"""Adaptive LangGraph orchestration for repository-grounded RAG.

The graph retrieves evidence, synthesizes an answer, verifies every concrete
claim against the indexed repository, and -- when evidence is insufficient --
refines the query and retries targeted retrieval up to a bounded number of
times before abstaining. This prevents unbounded agent loops and unnecessary
inference calls.
"""

from pathlib import Path
from time import perf_counter
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from app.core.config import settings
from app.models.ai import Citation, RAGResponse
from app.models.repository_file import RepositoryFile
from app.services.ai_provider import (
    context_char_count,
    generate_answer,
    limit_context,
    llm_available,
)
from app.services.citation_validation import (
    citations_in_context,
    validate_answer_citations,
)
from app.services.claim_verification import verify_answer
from app.services.embedding_indexer import retrieve_hybrid
from app.services.search_indexer import search_repository

MAX_ADAPTIVE_RETRIES = 2
TARGETED_SYMBOL_LIMIT = 6
ADDITIONAL_RETRIEVAL_LIMIT = 8


class RAGState(TypedDict, total=False):
    repository_id: str
    repository_path: Path
    indexed_files: list[RepositoryFile]
    question: str
    original_question: str
    retrieval_mode: Literal["hybrid", "lexical", "none"]
    citations: list[Citation]
    answer: str
    retrieval_ms: float
    generation_ms: float
    verification_ms: float
    context_chars: int
    input_tokens: int
    output_tokens: int
    total_tokens: int
    verification_report: dict[str, object] | None
    retry_count: int
    max_retries: int
    sufficient_evidence: bool | None
    abstained: bool
    refined_query: str | None
    provider: str | None
    llm_provider: str | None
    llm_model: str | None


def _empty_answer(reason: str) -> str:
    return reason


def retrieve_node(state: RAGState) -> RAGState:
    started_at = perf_counter()
    query = state.get("refined_query") or state["question"]
    mode, citations = retrieve_hybrid(
        state["repository_id"],
        state["repository_path"],
        state["indexed_files"],
        query,
    )
    return {
        "retrieval_mode": mode,
        "citations": citations,
        "retrieval_ms": round((perf_counter() - started_at) * 1000, 3),
    }


def synthesize_node(state: RAGState) -> RAGState:
    started_at = perf_counter()
    citations = state.get("citations", [])
    if not citations:
        return {
            "retrieval_mode": "none",
            "answer": (
                "No repository evidence was retrieved. Build the search or "
                "embedding index and refine the query."
            ),
            "generation_ms": 0.0,
            "context_chars": 0,
            "sufficient_evidence": False,
        }

    if not llm_available():
        locations = ", ".join(
            f"{item.path}:{item.start_line}" for item in citations[:5]
        )
        return {
            "answer": (
                "No LLM is available. Grounded evidence was retrieved from "
                f"{locations}; the answer is not synthesized."
            ),
            "generation_ms": 0.0,
            "context_chars": 0,
            "sufficient_evidence": False,
        }

    context = limit_context([
        (item.path, item.start_line, item.snippet) for item in citations
    ])
    visible_citations = citations_in_context(citations, context)
    generation = generate_answer(
        state["question"],
        context,
        provider=state.get("provider"),
    )
    answer = validate_answer_citations(generation.content, visible_citations)
    return {
        "answer": answer,
        "generation_ms": generation.latency_ms,
        "context_chars": context_char_count(context),
        "input_tokens": generation.input_tokens,
        "output_tokens": generation.output_tokens,
        "total_tokens": generation.total_tokens,
        "llm_provider": generation.provider,
        "llm_model": generation.model,
        "sufficient_evidence": None,
    }


def verify_node(state: RAGState) -> RAGState:
    started_at = perf_counter()
    answer = state.get("answer", "")
    citations = state.get("citations", [])
    if not citations:
        return {}
    report = verify_answer(
        state["repository_id"],
        state["repository_path"],
        state["indexed_files"],
        answer,
    )
    sufficient = not report.has_unsupported_claims
    return {
        "verification_report": report.to_dict(),
        "verification_ms": round((perf_counter() - started_at) * 1000, 3),
        "sufficient_evidence": sufficient,
    }


def _unsupported_symbol_names(report: dict[str, object]) -> list[str]:
    names: list[str] = []
    for result in report.get("results", []) or []:
        if result.get("classification") in {"contradicted", "insufficient_evidence"}:
            claim_type = result.get("claim_type")
            if claim_type in {"symbol", "method", "import"}:
                text = str(result.get("claim_text") or "").strip()
                if text:
                    names.append(text)
    seen: set[str] = set()
    ordered: list[str] = []
    for name in names:
        if name not in seen:
            seen.add(name)
            ordered.append(name)
    return ordered


def _targeted_symbol_search(
    repository_id: str,
    repository_path: Path,
    indexed_files: list[RepositoryFile],
    names: list[str],
) -> list[Citation]:
    if not names:
        return []
    query = " ".join(names[:TARGETED_SYMBOL_LIMIT])
    results = search_repository(
        repository_id,
        repository_path,
        indexed_files,
        query,
        ADDITIONAL_RETRIEVAL_LIMIT,
        include_snippets=False,
    )
    citations: list[Citation] = []
    seen: set[tuple[str, int]] = set()
    for result in results:
        key = (result.path, result.start_line)
        if key in seen:
            continue
        seen.add(key)
        citations.append(
            Citation(
                repository_id=result.repository_id,
                path=result.path,
                object_id=result.object_id,
                language=result.language,
                start_line=result.start_line,
                end_line=result.start_line,
                snippet=result.snippet,
            )
        )
    return citations[:ADDITIONAL_RETRIEVAL_LIMIT]


def refine_node(state: RAGState) -> RAGState:
    retry_count = int(state.get("retry_count", 0)) + 1
    report = state.get("verification_report") or {}
    symbol_names = _unsupported_symbol_names(report)
    original = state.get("original_question") or state["question"]
    refined = original
    if symbol_names:
        refined = f"{original} {' '.join(symbol_names[:TARGETED_SYMBOL_LIMIT])}"
    additional = _targeted_symbol_search(
        state["repository_id"],
        state["repository_path"],
        state["indexed_files"],
        symbol_names,
    )
    existing_citations = state.get("citations", [])
    seen = {
        (item.path, item.start_line) for item in existing_citations
    }
    merged = list(existing_citations)
    for citation in additional:
        if (citation.path, citation.start_line) not in seen:
            seen.add((citation.path, citation.start_line))
            merged.append(citation)

    return {
        "retry_count": retry_count,
        "refined_query": refined,
        "citations": merged,
        "answer": "",
        "sufficient_evidence": None,
        "verification_report": None,
    }


def abstain_node(state: RAGState) -> RAGState:
    citations = state.get("citations", [])
    locations = ", ".join(
        f"{item.path}:{item.start_line}" for item in citations[:5]
    ) or "none retrieved"
    return {
        "answer": (
            "Evidence-aware abstention: after bounded adaptive retrieval the "
            "repository does not contain sufficient grounded evidence to "
            "answer the question reliably. "
            f"Closest locations: {locations}."
        ),
        "abstained": True,
        "sufficient_evidence": False,
        "generation_ms": 0.0,
        "context_chars": 0,
    }


def _should_continue(state: RAGState) -> Literal["refine", "abstain", "end"]:
    if not state.get("citations"):
        return "end"
    if state.get("sufficient_evidence"):
        return "end"
    if int(state.get("retry_count", 0)) < int(state.get("max_retries", MAX_ADAPTIVE_RETRIES)):
        return "refine"
    return "abstain"


def run_rag_graph(
    repository_id: str,
    repository_path: Path,
    indexed_files: list[RepositoryFile],
    question: str,
    provider: str | None = None,
) -> RAGResponse:
    graph = StateGraph(RAGState)
    graph.add_node("retrieve", retrieve_node)
    graph.add_node("synthesize", synthesize_node)
    graph.add_node("verify", verify_node)
    graph.add_node("refine", refine_node)
    graph.add_node("abstain", abstain_node)

    graph.add_edge(START, "retrieve")
    graph.add_edge("retrieve", "synthesize")
    graph.add_edge("synthesize", "verify")
    graph.add_conditional_edges(
        "verify",
        _should_continue,
        {
            "refine": "refine",
            "abstain": "abstain",
            "end": END,
        },
    )
    graph.add_edge("refine", "retrieve")
    graph.add_edge("abstain", END)

    result = graph.compile().invoke({
        "repository_id": repository_id,
        "repository_path": repository_path,
        "indexed_files": indexed_files,
        "question": question,
        "original_question": question,
        "max_retries": MAX_ADAPTIVE_RETRIES,
        "retry_count": 0,
        "citations": [],
        "answer": "",
        "provider": provider,
    })

    return RAGResponse(
        repository_id=repository_id,
        answer=result.get("answer", "No answer was produced."),
        citations=result.get("citations", []),
        provider=result.get("llm_provider", settings.llm_provider),
        model=result.get("llm_model", settings.llm_model),
        retrieval_mode=result.get("retrieval_mode", "none"),
        retrieval_ms=result.get("retrieval_ms", 0.0),
        generation_ms=result.get("generation_ms", 0.0),
        verification_ms=result.get("verification_ms", 0.0),
        context_chars=result.get("context_chars", 0),
        input_tokens=result.get("input_tokens", 0),
        output_tokens=result.get("output_tokens", 0),
        total_tokens=result.get("total_tokens", 0),
        verification_report=result.get("verification_report"),
        retry_count=result.get("retry_count", 0),
        sufficient_evidence=result.get("sufficient_evidence"),
        abstained=result.get("abstained", False),
    )
