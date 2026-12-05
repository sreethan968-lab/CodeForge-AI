"""LangGraph review-only debugging, refactoring, and test drafts."""

from pathlib import Path
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from app.core.config import settings
from app.models.agent_draft import AgentDraft
from app.models.repository_file import RepositoryFile
from app.models.search import SearchResult
from app.services.ai_provider import generate_answer, llm_available
from app.services.search_indexer import search_repository


class DraftState(TypedDict, total=False):
    repository_id: str
    repository_path: Path
    indexed_files: list[RepositoryFile]
    kind: Literal["debug", "refactor", "test"]
    query: str
    evidence: list[SearchResult]
    draft: str


def retrieve_draft_evidence(state: DraftState) -> DraftState:
    evidence = search_repository(
        state["repository_id"],
        state["repository_path"],
        state["indexed_files"],
        state["query"],
        8,
    )
    return {"evidence": evidence}


def synthesize_draft(state: DraftState) -> DraftState:
    evidence = state.get("evidence", [])
    if not evidence:
        return {
            "draft": (
                "No repository evidence was retrieved. Build the search index "
                "and refine the query."
            )
        }
    if not llm_available():
        return {
            "draft": (
                "No LLM is available. The evidence is shown below, but no "
                "debugging, refactoring, or test draft can be generated."
            )
        }

    if state["kind"] == "debug":
        instruction = (
            "Produce a grounded debugging analysis. Explain the likely failure "
            "boundary, investigation steps, and verification checks. Do not claim "
            "to reproduce a bug unless evidence proves it."
        )
    elif state["kind"] == "refactor":
        instruction = (
            "Produce a reviewable refactoring proposal. Include a bounded plan "
            "and a conservative unified diff only if the evidence is sufficient. "
            "Do not invent files or APIs."
        )
    else:
        instruction = (
            "Produce repository-aware test cases and a reviewable test outline "
            "for existing behavior. Include normal, invalid, and edge cases "
            "without claiming tests were run."
        )

    draft = generate_answer(
        f"{instruction}\nRepository request: {state['query']}",
        [
            (item.path, item.start_line, item.snippet)
            for item in evidence
        ],
    )
    return {"draft": draft}


def run_workflow_draft_graph(
    repository_id: str,
    repository_path: Path,
    indexed_files: list[RepositoryFile],
    kind: Literal["debug", "refactor", "test"],
    query: str,
) -> AgentDraft:
    graph = StateGraph(DraftState)
    graph.add_node("retrieve", retrieve_draft_evidence)
    graph.add_node("draft", synthesize_draft)
    graph.add_edge(START, "retrieve")
    graph.add_edge("retrieve", "draft")
    graph.add_edge("draft", END)

    result = graph.compile().invoke({
        "repository_id": repository_id,
        "repository_path": repository_path,
        "indexed_files": indexed_files,
        "kind": kind,
        "query": query,
    })

    evidence = result.get("evidence", [])
    return AgentDraft(
        repository_id=repository_id,
        kind=kind,
        summary=(
            f"{kind.capitalize()} draft generated from "
            f"{len(evidence)} repository evidence match(es)."
            if evidence
            else f"{kind.capitalize()} draft has no repository evidence."
        ),
        draft=result.get("draft", "No draft was produced."),
        provider=settings.llm_provider,
        model=settings.llm_model,
        evidence=evidence,
    )
