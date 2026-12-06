"""LangGraph review-only debugging, refactoring, and test drafts."""

import subprocess
from pathlib import Path
from time import perf_counter
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from app.core.config import settings
from app.models.ai import Citation
from app.models.agent_draft import AgentDraft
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
from app.services.file_reader import read_file_content
from app.services.search_indexer import search_repository


class DraftState(TypedDict, total=False):
    repository_id: str
    repository_path: Path
    indexed_files: list[RepositoryFile]
    kind: Literal["debug", "refactor", "test"]
    query: str
    evidence: list[Citation]
    draft: str
    retrieval_ms: float
    generation_ms: float
    context_chars: int


def retrieve_draft_evidence(state: DraftState) -> DraftState:
    started_at = perf_counter()
    results = search_repository(
        state["repository_id"],
        state["repository_path"],
        state["indexed_files"],
        state["query"],
        12,
    )
    files_by_path = {file.path: file for file in state["indexed_files"]}
    evidence: list[Citation] = []
    seen_paths: set[str] = set()
    for result in results:
        if result.path in seen_paths:
            continue
        seen_paths.add(result.path)
        file = files_by_path.get(result.path)
        if file is None:
            continue
        start_line = max(1, result.start_line - 6)
        try:
            content = read_file_content(state["repository_path"], file)
        except (
            ValueError,
            OSError,
            subprocess.TimeoutExpired,
            subprocess.CalledProcessError,
        ):
            evidence.append(Citation(
                repository_id=result.repository_id,
                path=result.path,
                object_id=result.object_id,
                language=result.language,
                start_line=result.start_line,
                end_line=result.start_line,
                snippet=result.snippet,
            ))
            continue
        lines = content.content.splitlines()
        start_index = start_line - 1
        end_index = min(len(lines), start_index + 24)
        evidence.append(Citation(
            repository_id=result.repository_id,
            path=result.path,
            object_id=result.object_id,
            language=result.language,
            start_line=start_line,
            end_line=end_index,
            snippet="\n".join(lines[start_index:end_index]),
        ))
        if len(evidence) == 4:
            break
    return {
        "evidence": evidence,
        "retrieval_ms": round((perf_counter() - started_at) * 1000, 3),
    }


def synthesize_draft(state: DraftState) -> DraftState:
    started_at = perf_counter()
    evidence = state.get("evidence", [])
    if not evidence:
        return {
            "draft": (
                "No repository evidence was retrieved. Build the search index "
                "and refine the query."
            ),
            "generation_ms": 0.0,
            "context_chars": 0,
        }
    if not llm_available():
        return {
            "draft": (
                "No LLM is available. The evidence is shown below, but no "
                "debugging, refactoring, or test draft can be generated."
            ),
            "generation_ms": 0.0,
            "context_chars": 0,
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
            "only when their expected behavior is supported by the retrieved source. "
            "Do not invent APIs, input formats, or expected outcomes. Cite each "
            "case with the exact supporting [path:line]. If evidence is insufficient, "
            "state that instead of guessing. Do not claim tests were run."
        )

    context = limit_context([
            (item.path, item.start_line, item.snippet)
            for item in evidence
        ])
    visible_evidence = citations_in_context(evidence, context)
    draft = generate_answer(
        f"{instruction}\nRepository request: {state['query']}",
        context,
    )
    draft = validate_answer_citations(draft, visible_evidence)
    return {
        "draft": draft,
        "generation_ms": round((perf_counter() - started_at) * 1000, 3),
        "context_chars": context_char_count(context),
    }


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
        retrieval_ms=result.get("retrieval_ms", 0.0),
        generation_ms=result.get("generation_ms", 0.0),
        context_chars=result.get("context_chars", 0),
    )
