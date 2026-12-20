"""Adaptive LangGraph orchestration for repository-grounded RAG.

The graph retrieves evidence, reranks candidates, synthesizes an answer,
verifies concrete claims with calibrated evidence checks, and retries targeted
retrieval when evidence is insufficient. Verified absence, incomplete indexing,
and insufficient evidence are reported distinctly. Retrieval triggers, query
changes, added/removed context, quality, and outcomes are recorded in a trace.
"""

from pathlib import Path
from time import perf_counter
import re
from typing import Literal, TypedDict

from langgraph.graph import END, START, StateGraph

from app.core.config import settings
from app.models.ai import Citation, RAGResponse
from app.models.repository_file import RepositoryFile
from app.services import symbol_storage
from app.services.abstention import (
    assess_answer_verification,
    assess_question_evidence,
    combine_assessments,
)
from app.services.ai_provider import (
    context_char_count,
    generate_answer,
    limit_context,
    llm_available,
    llm_provider_available,
    ProviderUnavailableError,
    resolve_llm_provider,
)
from app.services.citation_validation import (
    citations_in_context,
    validate_answer_citations,
)
from app.services.claim_verification import verify_answer
from app.services.embedding_indexer import retrieve_hybrid
from app.services.search_indexer import search_repository, tokenize

MAX_ADAPTIVE_RETRIES = 2
TARGETED_SYMBOL_LIMIT = 6
ADDITIONAL_RETRIEVAL_LIMIT = 8
QUALITY_THRESHOLD = 0.35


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
    evidence_status: str | None
    quality: float
    quality_reasons: list[str]
    missing_entities: list[dict[str, object]]
    incomplete_entities: list[dict[str, object]]
    supported_entities: list[dict[str, object]]
    blocking_claims: list[dict[str, object]]
    retrieval_trace: list[dict[str, object]]
    entity_names: list[str]
    evidence_assessment: dict[str, object] | None


def _citation_key(citation: Citation) -> tuple[str, int]:
    return (citation.path, citation.start_line)


def _merge_citations(
    existing: list[Citation],
    additional: list[Citation],
) -> list[Citation]:
    merged = list(existing)
    seen = {_citation_key(item) for item in merged}
    for citation in additional:
        key = _citation_key(citation)
        if key not in seen:
            seen.add(key)
            merged.append(citation)
    return merged


def _citation_from_symbol(
    symbol,
    repository_id: str,
    file_lookup: dict[str, RepositoryFile],
) -> Citation | None:
    file = file_lookup.get(symbol.path)
    if file is None:
        return None
    language = getattr(symbol, "language", None) or file.language
    return Citation(
        repository_id=repository_id,
        path=symbol.path,
        object_id=symbol.object_id,
        language=language,
        start_line=int(symbol.start_line),
        end_line=int(symbol.end_line),
        snippet=symbol.signature or "",
    )


def _targeted_symbol_retrieval(
    repository_id: str,
    repository_path: Path,
    indexed_files: list[RepositoryFile],
    names: list[str],
) -> tuple[list[Citation], list[str], list[str]]:
    if not names:
        return [], [], []
    file_lookup = {file.path: file for file in indexed_files}
    citations: list[Citation] = []
    seen: set[tuple[str, int]] = set()
    found: list[str] = []
    not_found: list[str] = []

    def add(citation: Citation | None) -> None:
        if citation is None:
            return
        key = _citation_key(citation)
        if key not in seen:
            seen.add(key)
            citations.append(citation)

    for name in names[:TARGETED_SYMBOL_LIMIT]:
        symbols = symbol_storage.find_symbols(repository_id, name=name)
        if symbols:
            found.append(name)
            for symbol in symbols[:3]:
                add(_citation_from_symbol(symbol, repository_id, file_lookup))
                if getattr(symbol, "kind", None) in {"function", "method", "class"}:
                    for import_symbol in symbol_storage.find_symbols(
                        repository_id,
                        path=symbol.path,
                        kind="import",
                    )[:2]:
                        add(_citation_from_symbol(import_symbol, repository_id, file_lookup))
        else:
            not_found.append(name)

    if not_found:
        query = (
            " ".join(not_found[:TARGETED_SYMBOL_LIMIT])
            + " definition implementation source code"
        )
        for result in search_repository(
            repository_id,
            repository_path,
            indexed_files,
            query,
            ADDITIONAL_RETRIEVAL_LIMIT,
            include_snippets=False,
        ):
            add(
                Citation(
                    repository_id=result.repository_id,
                    path=result.path,
                    object_id=result.object_id,
                    language=result.language,
                    start_line=max(1, int(result.start_line)),
                    end_line=max(1, int(result.start_line)),
                    snippet=result.snippet,
                )
            )
    return citations[: ADDITIONAL_RETRIEVAL_LIMIT * 2], found, not_found


def _rerank_citations(
    citations: list[Citation],
    query: str,
    entity_names: list[str],
) -> tuple[list[Citation], bool]:
    terms = {term for term in tokenize(query) if len(term) > 2}
    names = [name.lower() for name in entity_names if name]

    def score(citation: Citation) -> float:
        text = f"{citation.path}\n{citation.snippet}".lower()
        term_hits = sum(1 for term in terms if term in text)
        entity_hits = sum(1 for name in names if name in text)
        return entity_hits * 3.0 + term_hits + min(len(citation.snippet), 800) / 800.0

    ordered = sorted(
        citations,
        key=lambda item: (
            -score(item),
            item.path.casefold(),
            item.start_line,
        ),
    )
    reranked = [_citation_key(item) for item in ordered] != [
        _citation_key(item) for item in citations
    ]
    return ordered, reranked


def _question_assessment(
    state: RAGState,
    citations: list[Citation],
) -> object:
    return assess_question_evidence(
        state["repository_id"],
        state["repository_path"],
        state["indexed_files"],
        state["question"],
        citations,
        quality_threshold=QUALITY_THRESHOLD,
    )


def _uncovered_symbol_names(
    repository_id: str,
    citations: list[Citation],
    supported_items: list[dict[str, object]],
) -> list[str]:
    names: list[str] = []
    for item in supported_items:
        claim = item.get("claim") or {}
        if claim.get("type") not in {"symbol", "method"}:
            continue
        name = claim.get("name") or item.get("name")
        if not name:
            continue
        symbols = symbol_storage.find_symbols(repository_id, name=str(name))
        if not symbols:
            continue
        covered = False
        for symbol in symbols[:5]:
            for citation in citations:
                if citation.path == symbol.path and citation.start_line <= symbol.end_line and citation.end_line >= symbol.start_line:
                    covered = True
                    break
                if citation.path == symbol.path and str(name).lower() in citation.snippet.lower():
                    covered = True
                    break
            if covered:
                break
        if not covered:
            names.append(str(name))
    return list(dict.fromkeys(names))


def _can_retry(state: RAGState) -> bool:
    return int(state.get("retry_count", 0)) < int(state.get("max_retries", MAX_ADAPTIVE_RETRIES))


def _route_after_retrieve(state: RAGState) -> Literal["synthesize", "refine", "abstain"]:
    if not state.get("citations"):
        return "abstain"
    if state.get("evidence_status") == "missing_entity":
        return "refine" if _can_retry(state) else "abstain"
    return "synthesize"


def _route_after_refine(state: RAGState) -> Literal["retrieve", "abstain"]:
    if not state.get("citations"):
        return "abstain"
    if state.get("evidence_status") == "missing_entity":
        return "retrieve" if _can_retry(state) else "abstain"
    return "retrieve"


def retrieve_node(state: RAGState) -> RAGState:
    started_at = perf_counter()
    query = state.get("refined_query") or state["question"]
    mode, fresh_citations = retrieve_hybrid(
        state["repository_id"],
        state["repository_path"],
        state["indexed_files"],
        query,
    )
    previous_citations = list(state.get("citations", []))
    citations = _merge_citations(previous_citations, fresh_citations)
    merged_from_previous = len(citations) - len(fresh_citations)
    entity_names = list(state.get("entity_names", []))
    citations, reranked = _rerank_citations(citations, query, entity_names)
    assessment = _question_assessment(state, citations)

    uncovered = _uncovered_symbol_names(
        state["repository_id"], citations, assessment.supported_entities
    )
    targeted_found: list[str] = []
    targeted_not_found: list[str] = []
    targeted_added = 0
    remaining_names: list[str] = []
    if uncovered:
        additional, targeted_found, targeted_not_found = _targeted_symbol_retrieval(
            state["repository_id"],
            state["repository_path"],
            state["indexed_files"],
            uncovered,
        )
        merged = _merge_citations(citations, additional)
        merged, reranked_targeted = _rerank_citations(
            merged, query, entity_names + uncovered
        )
        targeted_added = len(merged) - len(citations)
        citations = merged
        reranked = reranked or reranked_targeted
        assessment = _question_assessment(state, citations)
        remaining = _uncovered_symbol_names(
            state["repository_id"], citations, assessment.supported_entities
        )
        remaining_names = remaining
        if remaining and assessment.status == "sufficient":
            assessment.status = "insufficient_evidence"
            assessment.recommendations = [
                "The definition of a supported symbol was not retrieved; "
                "targeted retrieval could not cover it."
            ]
        for name in uncovered + remaining:
            if name not in entity_names:
                entity_names.append(name)

    for check in assessment.entity_checks:
        name = check.name or check.path
        if name and name not in entity_names:
            entity_names.append(name)

    trace = list(state.get("retrieval_trace", []))
    trace.append({
        "step": "retrieve",
        "trigger": "initial" if int(state.get("retry_count", 0)) == 0 else "retry",
        "query": query,
        "retrieval_mode": mode,
        "previous_citation_count": len(previous_citations),
        "fresh_citation_count": len(fresh_citations),
        "merged_citation_count": len(citations),
        "merged_from_previous": merged_from_previous,
        "citation_count": len(citations),
        "reranked": reranked,
        "targeted_added": targeted_added,
        "found_symbols": targeted_found,
        "not_found_symbols": targeted_not_found,
        "uncovered_remaining": remaining_names,
        "quality": assessment.quality,
        "evidence_status": assessment.status,
        "missing_count": len(assessment.missing_entities),
        "incomplete_count": len(assessment.incomplete_entities),
        "retry_count": int(state.get("retry_count", 0)),
    })

    return {
        "retrieval_mode": mode,
        "citations": citations,
        "retrieval_ms": round((perf_counter() - started_at) * 1000, 3),
        "evidence_status": assessment.status,
        "quality": assessment.quality,
        "quality_reasons": assessment.quality_reasons,
        "missing_entities": assessment.missing_entities,
        "incomplete_entities": assessment.incomplete_entities,
        "supported_entities": assessment.supported_entities,
        "blocking_claims": [],
        "retrieval_trace": trace,
        "entity_names": entity_names,
        "evidence_assessment": assessment.to_dict(),
    }


def synthesize_node(state: RAGState) -> RAGState:
    started_at = perf_counter()
    citations = state.get("citations", [])
    if not citations:
        trace = list(state.get("retrieval_trace", []))
        trace.append({
            "step": "synthesize",
            "trigger": "no_citations",
            "query": state.get("refined_query") or state["question"],
            "citation_count": 0,
            "evidence_status": "no_evidence",
        })
        return {
            "answer": (
                "No repository evidence was retrieved. Build the search or "
                "embedding index and refine the query."
            ),
            "generation_ms": 0.0,
            "context_chars": 0,
            "sufficient_evidence": False,
            "evidence_status": "no_evidence",
            "quality": 0.0,
            "quality_reasons": ["no citations"],
            "missing_entities": [],
            "incomplete_entities": [],
            "supported_entities": [],
            "blocking_claims": [],
            "retrieval_trace": trace,
            "evidence_assessment": {
                "status": "no_evidence",
                "quality": 0.0,
                "quality_reasons": ["no citations"],
                "missing_entities": [],
                "incomplete_entities": [],
                "supported_entities": [],
                "blocking_claims": [],
                "recommendations": ["Retrieve evidence or abstain."],
            },
        }

    provider = state.get("provider")
    if provider is None:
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
                "evidence_status": "insufficient_evidence",
                "quality": 0.0,
                "retrieval_trace": list(state.get("retrieval_trace", [])),
            }
    elif not llm_available(provider):
        raise ProviderUnavailableError(
            f"Selected LLM provider {provider!r} is unavailable or unconfigured. "
            "Refusing to fall back to another provider."
        )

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
        "evidence_status": None,
        "verification_report": None,
        "retrieval_trace": list(state.get("retrieval_trace", [])),
    }


def verify_node(state: RAGState) -> RAGState:
    started_at = perf_counter()
    answer = state.get("answer", "")
    citations = state.get("citations", [])
    if not citations or not answer:
        return {}

    report = verify_answer(
        state["repository_id"],
        state["repository_path"],
        state["indexed_files"],
        answer,
        context_paths=[item.path for item in citations],
    )
    question_assessment = _question_assessment(state, citations)
    answer_assessment = assess_answer_verification(
        state["question"],
        citations,
        report,
        quality_threshold=QUALITY_THRESHOLD,
    )
    combined = combine_assessments(question_assessment, answer_assessment)
    trace = list(state.get("retrieval_trace", []))
    trace.append({
        "step": "verify",
        "trigger": "initial" if int(state.get("retry_count", 0)) == 0 else "retry",
        "query": state.get("refined_query") or state["question"],
        "citation_count": len(citations),
        "quality": combined.quality,
        "evidence_status": combined.status,
        "missing_count": len(combined.missing_entities),
        "incomplete_count": len(combined.incomplete_entities),
        "blocking_claim_count": len(combined.blocking_claims),
        "claim_summary": report.summary,
        "has_blocking_unsupported_claims": report.has_blocking_unsupported_claims,
        "retry_count": int(state.get("retry_count", 0)),
    })

    return {
        "verification_report": report.to_dict(),
        "verification_ms": round((perf_counter() - started_at) * 1000, 3),
        "sufficient_evidence": combined.status == "sufficient",
        "evidence_status": combined.status,
        "quality": combined.quality,
        "quality_reasons": combined.quality_reasons,
        "missing_entities": combined.missing_entities,
        "incomplete_entities": combined.incomplete_entities,
        "supported_entities": combined.supported_entities,
        "blocking_claims": combined.blocking_claims,
        "retrieval_trace": trace,
        "evidence_assessment": combined.to_dict(),
    }


def _claim_names_from_items(items: list[dict[str, object]]) -> list[str]:
    names: list[str] = []
    for item in items:
        name = item.get("name")
        if not name:
            claim = item.get("claim") or {}
            name = claim.get("name") or claim.get("module") or claim.get("path")
        if name:
            names.append(str(name))
    return names


def _blocking_names(claims: list[dict[str, object]]) -> list[str]:
    names: list[str] = []
    for claim in claims:
        claim_type = claim.get("claim_type")
        text = str(claim.get("claim_text") or "")
        if claim_type in {"symbol", "method", "import"}:
            match = re.search(r"[A-Za-z_]\w*", text)
            if match:
                names.append(match.group(0))
        elif claim.get("path"):
            names.append(str(claim["path"]))
    return names


def refine_node(state: RAGState) -> RAGState:
    retry_count = int(state.get("retry_count", 0)) + 1
    previous_assessment = state.get("evidence_assessment") or {}
    missing = state.get("missing_entities") or previous_assessment.get("missing_entities", [])
    incomplete = state.get("incomplete_entities") or previous_assessment.get("incomplete_entities", [])
    blocking = state.get("blocking_claims") or previous_assessment.get("blocking_claims", [])

    names = _claim_names_from_items(list(missing) + list(incomplete))
    names.extend(_blocking_names(list(blocking)))
    names.extend(state.get("entity_names", []))
    names = list(dict.fromkeys(names))[: TARGETED_SYMBOL_LIMIT * 2]

    original = state.get("original_question") or state["question"]
    refined = original
    if names:
        refined = (
            f"{original} "
            + " ".join(names[:TARGETED_SYMBOL_LIMIT])
            + " exact symbol definition implementation source code"
        )

    additional, found, not_found = _targeted_symbol_retrieval(
        state["repository_id"],
        state["repository_path"],
        state["indexed_files"],
        names,
    )
    merged = _merge_citations(state.get("citations", []), additional)
    merged, reranked = _rerank_citations(merged, refined, names)
    assessment = _question_assessment(state, merged)

    trace = list(state.get("retrieval_trace", []))
    trace.append({
        "step": "refine",
        "trigger": "insufficient_evidence",
        "query": refined,
        "citation_count": len(merged),
        "added_count": len(merged) - len(state.get("citations", [])),
        "reranked": reranked,
        "found_symbols": found,
        "not_found_symbols": not_found,
        "quality": assessment.quality,
        "evidence_status": assessment.status,
        "missing_count": len(assessment.missing_entities),
        "incomplete_count": len(assessment.incomplete_entities),
        "retry_count": retry_count,
    })

    return {
        "retry_count": retry_count,
        "refined_query": refined,
        "citations": merged,
        "answer": "",
        "sufficient_evidence": None,
        "verification_report": None,
        "evidence_status": assessment.status,
        "quality": assessment.quality,
        "quality_reasons": assessment.quality_reasons,
        "missing_entities": assessment.missing_entities,
        "incomplete_entities": assessment.incomplete_entities,
        "supported_entities": assessment.supported_entities,
        "blocking_claims": list(state.get("blocking_claims", [])),
        "retrieval_trace": trace,
        "entity_names": names,
        "evidence_assessment": assessment.to_dict(),
    }


def abstain_node(state: RAGState) -> RAGState:
    assessment = state.get("evidence_assessment") or {}
    status = str(
        assessment.get("status")
        or state.get("evidence_status")
        or "insufficient_evidence"
    )
    missing = assessment.get("missing_entities") or state.get("missing_entities") or []
    incomplete = assessment.get("incomplete_entities") or state.get("incomplete_entities") or []
    citations = state.get("citations", [])
    locations = ", ".join(
        f"{item.path}:{item.start_line}" for item in citations[:5]
    ) or "none retrieved"

    def describe(items: list[dict[str, object]]) -> str:
        parts = []
        for item in items[:6]:
            claim = item.get("claim") or {}
            name = item.get("name") or claim.get("name") or claim.get("module") or claim.get("path")
            path = item.get("path") or claim.get("path")
            parts.append(f"{name or 'entity'}" + (f" in {path}" if path else ""))
        return "; ".join(parts) or "the requested entity"

    if status == "missing_entity":
        answer = (
            "Evidence-aware abstention (verified absence): "
            f"{describe(list(missing) + list(incomplete))} is not present in "
            "the parsed indexed repository. I will not invent an implementation "
            "or behavior for it."
        )
    elif status == "incomplete_indexing":
        answer = (
            "Evidence-aware abstention (incomplete indexing/verification): "
            f"{describe(list(incomplete) + list(missing))} could not be verified, "
            "so absence is not confirmed. Closest evidence: "
            f"{locations}."
        )
    elif status == "no_evidence":
        answer = (
            "Evidence-aware abstention (no evidence): no repository evidence "
            "was retrieved. I cannot answer reliably without building or "
            "refreshing the search/embedding index."
        )
    else:
        answer = (
            "Evidence-aware abstention (insufficient evidence): after "
            f"{int(state.get('retry_count', 0))} bounded retrieval attempt(s), "
            "the repository does not provide enough grounded evidence to answer "
            f"reliably. Closest evidence: {locations}."
        )

    trace = list(state.get("retrieval_trace", []))
    trace.append({
        "step": "abstain",
        "trigger": status,
        "query": state.get("refined_query") or state["question"],
        "citation_count": len(citations),
        "quality": float(assessment.get("quality") or state.get("quality") or 0.0),
        "evidence_status": status,
        "missing_count": len(missing),
        "incomplete_count": len(incomplete),
        "retry_count": int(state.get("retry_count", 0)),
    })
    return {
        "answer": answer,
        "abstained": True,
        "sufficient_evidence": False,
        "generation_ms": 0.0,
        "context_chars": 0,
        "evidence_status": status,
        "quality": float(assessment.get("quality") or state.get("quality") or 0.0),
        "quality_reasons": list(assessment.get("quality_reasons") or state.get("quality_reasons") or []),
        "missing_entities": list(missing),
        "incomplete_entities": list(incomplete),
        "supported_entities": list(assessment.get("supported_entities") or state.get("supported_entities") or []),
        "blocking_claims": list(assessment.get("blocking_claims") or state.get("blocking_claims") or []),
        "retrieval_trace": trace,
        "evidence_assessment": assessment,
    }


def _should_continue(
    state: RAGState,
) -> Literal["refine", "abstain", "end"]:
    if not state.get("citations"):
        return "abstain"
    status = state.get("evidence_status") or "insufficient_evidence"
    if status == "sufficient":
        return "end"
    if status == "missing_entity":
        return "refine" if _can_retry(state) else "abstain"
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
    effective_provider = resolve_llm_provider(provider)
    if provider is not None:
        if not llm_provider_available(effective_provider):
            raise ProviderUnavailableError(
                f"Selected LLM provider {effective_provider!r} is unavailable or "
                "unconfigured. Refusing to fall back to another provider."
            )
        state_provider: str | None = effective_provider
    elif effective_provider == "none":
        # No explicit provider and no default LLM: retrieve, then return the
        # existing grounded-evidence response without synthesis.
        state_provider = None
    else:
        # The default provider is used when available; the synthesize node
        # still evaluates it and returns the no-LLM response if unavailable.
        state_provider = None

    graph = StateGraph(RAGState)
    graph.add_node("retrieve", retrieve_node)
    graph.add_node("synthesize", synthesize_node)
    graph.add_node("verify", verify_node)
    graph.add_node("refine", refine_node)
    graph.add_node("abstain", abstain_node)

    graph.add_edge(START, "retrieve")
    graph.add_conditional_edges(
        "retrieve",
        _route_after_retrieve,
        {"synthesize": "synthesize", "refine": "refine", "abstain": "abstain"},
    )
    graph.add_edge("synthesize", "verify")
    graph.add_conditional_edges(
        "verify",
        _should_continue,
        {"refine": "refine", "abstain": "abstain", "end": END},
    )
    graph.add_conditional_edges(
        "refine",
        _route_after_refine,
        {"retrieve": "retrieve", "abstain": "abstain"},
    )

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
        "provider": state_provider,
        "retrieval_trace": [],
        "entity_names": [],
    })

    return RAGResponse(
        repository_id=repository_id,
        answer=result.get("answer", "No answer was produced."),
        citations=result.get("citations", []),
        provider=result.get(
            "llm_provider",
            effective_provider if provider is not None else settings.llm_provider,
        ),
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
        evidence_status=result.get("evidence_status"),
        quality=float(result.get("quality") or 0.0),
        missing_entities=list(result.get("missing_entities") or []),
        incomplete_entities=list(result.get("incomplete_entities") or []),
        supported_entities=list(result.get("supported_entities") or []),
        blocking_claims=list(result.get("blocking_claims") or []),
        retrieval_trace=list(result.get("retrieval_trace") or []),
        evidence_assessment=result.get("evidence_assessment"),
    )