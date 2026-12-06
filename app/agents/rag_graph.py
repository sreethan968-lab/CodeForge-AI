"""LangGraph orchestration for repository-grounded RAG."""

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
from app.services.embedding_indexer import retrieve_hybrid


class RAGState(TypedDict, total=False):
    repository_id: str
    repository_path: Path
    indexed_files: list[RepositoryFile]
    question: str
    retrieval_mode: Literal["hybrid", "lexical", "none"]
    citations: list[Citation]
    answer: str
    retrieval_ms: float
    generation_ms: float
    context_chars: int


def retrieve_node(state: RAGState) -> RAGState:
    started_at = perf_counter()
    mode, citations = retrieve_hybrid(
        state["repository_id"],
        state["repository_path"],
        state["indexed_files"],
        state["question"],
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
        }

    if not llm_available():
        locations = ", ".join(
            f"{item.path}:{item.start_line}"
            for item in citations[:5]
        )
        return {
            "answer": (
                "No LLM is available. Grounded evidence was retrieved from "
                f"{locations}; the answer is not synthesized."
            ),
            "generation_ms": 0.0,
            "context_chars": 0,
        }

    context = limit_context([
            (item.path, item.start_line, item.snippet)
            for item in citations
        ])
    visible_citations = citations_in_context(citations, context)
    answer = generate_answer(state["question"], context)
    answer = validate_answer_citations(answer, visible_citations)
    return {
        "answer": answer,
        "generation_ms": round((perf_counter() - started_at) * 1000, 3),
        "context_chars": context_char_count(context),
    }


def run_rag_graph(
    repository_id: str,
    repository_path: Path,
    indexed_files: list[RepositoryFile],
    question: str,
) -> RAGResponse:
    graph = StateGraph(RAGState)
    graph.add_node("retrieve", retrieve_node)
    graph.add_node("synthesize", synthesize_node)
    graph.add_edge(START, "retrieve")
    graph.add_edge("retrieve", "synthesize")
    graph.add_edge("synthesize", END)

    result = graph.compile().invoke({
        "repository_id": repository_id,
        "repository_path": repository_path,
        "indexed_files": indexed_files,
        "question": question,
    })

    return RAGResponse(
        repository_id=repository_id,
        answer=result.get("answer", "No answer was produced."),
        citations=result.get("citations", []),
        provider=settings.llm_provider,
        model=settings.llm_model,
        retrieval_mode=result.get("retrieval_mode", "none"),
        retrieval_ms=result.get("retrieval_ms", 0.0),
        generation_ms=result.get("generation_ms", 0.0),
        context_chars=result.get("context_chars", 0),
    )
