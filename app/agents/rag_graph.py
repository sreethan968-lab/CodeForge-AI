"""LangGraph orchestration for repository-grounded RAG."""

from pathlib import Path
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from app.core.config import settings
from app.models.ai import Citation, RAGResponse
from app.models.repository_file import RepositoryFile
from app.services.ai_provider import generate_answer, llm_available
from app.services.embedding_indexer import retrieve_hybrid


class RAGState(TypedDict, total=False):
    repository_id: str
    repository_path: Path
    indexed_files: list[RepositoryFile]
    question: str
    retrieval_mode: Literal["hybrid", "lexical", "none"]
    citations: list[Citation]
    answer: str


def retrieve_node(state: RAGState) -> RAGState:
    mode, citations = retrieve_hybrid(
        state["repository_id"],
        state["repository_path"],
        state["indexed_files"],
        state["question"],
    )
    return {
        "retrieval_mode": mode,
        "citations": citations,
    }


def synthesize_node(state: RAGState) -> RAGState:
    citations = state.get("citations", [])
    if not citations:
        return {
            "retrieval_mode": "none",
            "answer": (
                "No repository evidence was retrieved. Build the search or "
                "embedding index and refine the query."
            ),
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
        }

    answer = generate_answer(
        state["question"],
        [
            (item.path, item.start_line, item.snippet)
            for item in citations
        ],
    )
    return {"answer": answer}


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
    )
