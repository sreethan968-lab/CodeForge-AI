"""Phase 6 benchmark harness: four architectures, real local Ollama inference.

Architectures (same model, same questions, same conditions):
  A. llm_only      - LLM generates from the question alone (no retrieval)
  B. semantic_rag  - semantic (embedding) retrieval only -> synthesize (no verify/retry)
  C. hybrid_rag    - hybrid (lexical+semantic) retrieval -> synthesize (no verify/retry)
  D. adaptive_hybrid_verified - full adaptive hybrid RAG with claim verification and retries

Each run is incremental/resumable: results are appended to JSONL keyed by
(question_id, architecture); re-running skips completed pairs. Evaluation
data (this file's dataset) is separate from any threshold tuning.

Metrics are computed per the documented formulas in evaluation/METRICS.md.
No mocked answers are used as evidence of AI accuracy; all A/B/C/D generations
come from the local Ollama model (qwen2.5-coder:7b) unless unavailable, in
which case the run records an explicit provider error rather than a fake answer.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.agents.rag_graph import run_rag_graph  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.core.database import get_connection  # noqa: E402
from app.models.repository_file import RepositoryFile  # noqa: E402
from app.services.ai_provider import generate_answer, llm_available  # noqa: E402
from app.services.claim_verification import verify_answer  # noqa: E402
from app.services.embedding_indexer import (  # noqa: E402
    embedding_available,
    generate_embedding,
    list_embeddings,
    retrieve_hybrid,
    score_embeddings,
)
from app.services.file_storage import list_files  # noqa: E402
from app.services.file_reader import read_file_content  # noqa: E402
from app.services.repository_service import WORKSPACE  # noqa: E402
from app.services.search_indexer import find_snippet, search_repository, tokenize  # noqa: E402

from evaluation.dataset import REPOSITORIES, load_questions  # noqa: E402

ARCHITECTURES = ["llm_only", "semantic_rag", "hybrid_rag", "adaptive_hybrid_verified"]
ARCH_LABEL = {
    "llm_only": "A. LLM-only (no retrieval)",
    "semantic_rag": "B. Semantic RAG",
    "hybrid_rag": "C. Hybrid RAG",
    "adaptive_hybrid_verified": "D. Adaptive hybrid RAG + claim verification",
}


def _repo_files(repository_id: str) -> list[RepositoryFile]:
    return list_files(repository_id)


def _resolve_snippet(
    repository_path: Path,
    file: RepositoryFile,
    start_line: int,
    end_line: int,
    query_terms: set[str] | None = None,
) -> tuple[int, int, str]:
    try:
        content = read_file_content(repository_path, file).content
    except Exception:
        return max(1, start_line), max(1, end_line), ""
    lines = content.splitlines()
    if not lines:
        return 1, 1, ""
    start = max(1, min(int(start_line), len(lines)))
    end = max(start, min(int(end_line), len(lines)))
    snippet = "\n".join(lines[start - 1:end])
    if not snippet and query_terms:
        start, snippet = find_snippet(content, query_terms)
        end = start + len(snippet.splitlines()) - 1
    return start, end, snippet


def _semantic_only_retrieval(
    repository_id: str,
    repository_path: Path,
    files: list[RepositoryFile],
    query: str,
    limit: int = 8,
) -> tuple[str, list]:
    """Semantic-only retrieval: embed the query, rank stored chunks by cosine
    similarity, and build citations (no lexical fusion)."""
    embeddings = list_embeddings(
        repository_id, settings.embedding_provider, settings.embedding_model
    )
    if not embeddings or not embedding_available():
        return "none", []

    current_revisions = {f.path: f.object_id for f in files}
    query_vector = generate_embedding(query)
    query_terms = set(tokenize(query))
    scored = score_embeddings(
        repository_id, embeddings, current_revisions, query_vector
    )

    file_lookup = {f.path: f for f in files}
    citations = []
    for score, row in scored[:limit]:
        path = str(row["path"])
        file = file_lookup.get(path)
        if file is None:
            continue
        start_line = max(1, int(row["start_line"]))
        end_line = max(start_line, int(row["end_line"]))
        start_line, end_line, snippet = _resolve_snippet(
            repository_path,
            file,
            start_line,
            end_line,
            query_terms,
        )
        citations.append(
            {
                "repository_id": repository_id,
                "path": path,
                "object_id": str(row["object_id"]),
                "language": file.language,
                "start_line": start_line,
                "end_line": end_line,
                "snippet": snippet,
                "_score": score,
            }
        )
    return "semantic", citations


def _citation_dict(c) -> dict:
    """Normalize a Citation (pydantic) or dict to a plain dict."""
    if isinstance(c, dict):
        return c
    if hasattr(c, "model_dump"):
        return c.model_dump()
    if hasattr(c, "dict"):
        return c.dict()
    return {"path": getattr(c, "path", None), "start_line": getattr(c, "start_line", 0),
            "end_line": getattr(c, "end_line", 0), "snippet": getattr(c, "snippet", "")}


def _lexical_only_retrieval(
    repository_id: str,
    repository_path: Path,
    files: list[RepositoryFile],
    query: str,
    limit: int = 8,
) -> tuple[str, list]:
    """Lexical-only retrieval: keyword search, no semantic fusion."""
    lexical = search_repository(
        repository_id, repository_path, files, query, max(limit * 3, 24), include_snippets=False
    )
    file_lookup = {f.path: f for f in files}
    query_terms = set(tokenize(query))
    citations = []
    for candidate in lexical[:limit]:
        # search_repository returns SearchResult (pydantic) objects; normalize.
        if isinstance(candidate, dict):
            path = str(candidate["path"])
            object_id = str(candidate["object_id"])
            start_line = int(candidate["start_line"])
            end_line = max(start_line, int(candidate.get("end_line", start_line)))
        else:
            path = str(candidate.path)
            object_id = str(candidate.object_id)
            start_line = max(1, int(candidate.start_line))
            end_line = max(start_line, int(getattr(candidate, "end_line", start_line) or start_line))
        file = file_lookup.get(path)
        if file is None:
            continue
        start_line, end_line, snippet = _resolve_snippet(
            repository_path,
            file,
            start_line,
            end_line,
            query_terms,
        )
        citations.append({
            "repository_id": repository_id,
            "path": path,
            "object_id": object_id,
            "language": file.language,
            "start_line": start_line,
            "end_line": end_line,
            "snippet": snippet,
        })
    return "lexical", citations


def _synthesize(
    question: str,
    citations: list,
    provider: str | None = None,
) -> dict:
    """Synthesize an answer from retrieved citations via the LLM."""
    normalized = [_citation_dict(c) for c in citations]
    if not normalized:
        return {
            "answer": "No repository evidence was retrieved; cannot answer grounded.",
            "citations": [],
            "generation_ms": 0.0,
            "context_chars": 0,
            "input_tokens": 0,
            "output_tokens": 0,
            "total_tokens": 0,
            "provider": settings.llm_model,
            "model": settings.llm_model,
        }
    context = [(c["path"], c["start_line"], c["snippet"]) for c in normalized]
    generation = generate_answer(question, context, provider=provider)
    return {
        "answer": generation.content,
        "citations": normalized,
        "generation_ms": generation.latency_ms,
        "context_chars": sum(len(c["snippet"]) for c in normalized),
        "input_tokens": generation.input_tokens,
        "output_tokens": generation.output_tokens,
        "total_tokens": generation.total_tokens,
        "provider": generation.provider,
        "model": generation.model,
    }


def run_architecture(
    architecture: str,
    question: dict,
    repository_id: str,
    repository_path: Path,
    files: list[RepositoryFile],
) -> dict:
    """Run one architecture for one question and return a result record."""
    started = time.perf_counter()
    result: dict[str, Any] = {
        "question_id": question["id"],
        "category": question["category"],
        "repo": question["repo"],
        "architecture": architecture,
        "architecture_label": ARCH_LABEL[architecture],
        "error": None,
    }

    try:
        if architecture == "llm_only":
            # A. No retrieval: LLM answers from the question alone.
            gen = generate_answer(question["question"], [], provider=None)
            result.update({
                "answer": gen.content,
                "citations": [],
                "retrieval_mode": "none",
                "retrieval_ms": 0.0,
                "generation_ms": gen.latency_ms,
                "context_chars": 0,
                "input_tokens": gen.input_tokens,
                "output_tokens": gen.output_tokens,
                "total_tokens": gen.total_tokens,
                "provider": gen.provider,
                "model": gen.model,
                "retry_count": 0,
                "sufficient_evidence": None,
                "abstained": False,
                "verification_report": None,
            })

        elif architecture == "semantic_rag":
            # B. Semantic retrieval only -> synthesize (no verify/retry).
            t_retrieve = time.perf_counter()
            mode, citations = _semantic_only_retrieval(
                repository_id, repository_path, files, question["question"]
            )
            retrieval_ms = round((time.perf_counter() - t_retrieve) * 1000, 3)
            syn = _synthesize(question["question"], citations)
            result.update({
                "answer": syn["answer"],
                "citations": syn["citations"],
                "retrieval_mode": mode,
                "retrieval_ms": retrieval_ms,
                "generation_ms": syn["generation_ms"],
                "context_chars": syn["context_chars"],
                "input_tokens": syn["input_tokens"],
                "output_tokens": syn["output_tokens"],
                "total_tokens": syn["total_tokens"],
                "provider": syn["provider"],
                "model": syn["model"],
                "retry_count": 0,
                "sufficient_evidence": None,
                "abstained": False,
                "verification_report": None,
            })

        elif architecture == "hybrid_rag":
            # C. Hybrid (lexical+semantic) retrieval -> synthesize (no verify/retry).
            t_retrieve = time.perf_counter()
            mode, citations = retrieve_hybrid(
                repository_id, repository_path, files, question["question"]
            )
            retrieval_ms = round((time.perf_counter() - t_retrieve) * 1000, 3)
            syn = _synthesize(question["question"], citations)
            result.update({
                "answer": syn["answer"],
                "citations": syn["citations"],
                "retrieval_mode": mode,
                "retrieval_ms": retrieval_ms,
                "generation_ms": syn["generation_ms"],
                "context_chars": syn["context_chars"],
                "input_tokens": syn["input_tokens"],
                "output_tokens": syn["output_tokens"],
                "total_tokens": syn["total_tokens"],
                "provider": syn["provider"],
                "model": syn["model"],
                "retry_count": 0,
                "sufficient_evidence": None,
                "abstained": False,
                "verification_report": None,
            })

        elif architecture == "adaptive_hybrid_verified":
            # D. Full adaptive hybrid RAG with claim verification and retries.
            response = run_rag_graph(
                repository_id,
                repository_path,
                files,
                question["question"],
                provider=None,
            )
            result.update({
                "answer": response.answer,
                "citations": [c.model_dump() if hasattr(c, "model_dump") else dict(c) for c in response.citations],
                "retrieval_mode": response.retrieval_mode,
                "retrieval_ms": response.retrieval_ms,
                "generation_ms": response.generation_ms,
                "context_chars": response.context_chars,
                "input_tokens": 0,
                "output_tokens": 0,
                "total_tokens": 0,
                "provider": response.provider,
                "model": response.model,
                "retry_count": response.retry_count,
                "sufficient_evidence": response.sufficient_evidence,
                "abstained": response.abstained,
                "verification_report": response.verification_report,
                "evidence_status": response.evidence_status,
                "quality": response.quality,
                "missing_entities": response.missing_entities,
                "incomplete_entities": response.incomplete_entities,
                "supported_entities": response.supported_entities,
                "blocking_claims": response.blocking_claims,
                "retrieval_trace": response.retrieval_trace,
                "evidence_assessment": response.evidence_assessment,
            })
        else:
            raise ValueError(f"unknown architecture: {architecture}")
    except Exception as exc:  # record provider/infra errors explicitly
        result["error"] = f"{type(exc).__name__}: {exc}"

    result["wall_ms"] = round((time.perf_counter() - started) * 1000, 3)
    return result


def _relevant_paths(question: dict) -> set[str]:
    return {f["path"] for f in question.get("relevant_files", [])}


def _retrieval_metrics(
    result: dict, question: dict, limit: int = 8
) -> dict[str, float]:
    """Recall@K and MRR against the question's reference files."""
    expected = _relevant_paths(question)
    retrieved = [c.get("path") for c in (result.get("citations") or [])][:limit]
    if not expected:
        # Unanswerable/nonexistent: retrieval "success" is abstention, not recall.
        return {"recall_at_k": 0.0, "mrr": 0.0, "retrieved_count": len(retrieved)}
    hits = len(set(retrieved) & expected)
    recall = hits / len(expected)
    rr = 0.0
    for rank, path in enumerate(retrieved, start=1):
        if path in expected:
            rr = 1.0 / rank
            break
    return {"recall_at_k": round(recall, 4), "mrr": round(rr, 4), "retrieved_count": len(retrieved)}


def _verification_metrics(result: dict) -> dict[str, object]:
    """From the claim-verification report (architecture D)."""
    report = result.get("verification_report")
    if not report:
        return {
            "claims_total": 0,
            "claims_supported": 0,
            "claims_unsupported": 0,
            "blocking_unsupported_claims": 0,
            "has_blocking_unsupported_claims": False,
        }
    summary = report.get("summary", {}) if isinstance(report, dict) else {}
    total = summary.get("total_claims", report.get("total_claims", 0)) if isinstance(report, dict) else 0
    supported = summary.get("supported", 0) if isinstance(summary, dict) else 0
    unsupported = summary.get("contradicted", 0) + summary.get("insufficient_evidence", 0)
    if isinstance(report, dict):
        total = report.get("total_claims", total)
        summary = report.get("summary", summary)
        supported = summary.get("supported", supported)
        unsupported = summary.get("contradicted", 0) + summary.get("insufficient_evidence", 0)
    return {
        "claims_total": total,
        "claims_supported": supported,
        "claims_unsupported": unsupported,
        "blocking_unsupported_claims": int(
            report.get("blocking_unsupported_claims", 0)
        ) if isinstance(report, dict) else 0,
        "has_blocking_unsupported_claims": bool(
            report.get("has_blocking_unsupported_claims", False)
        ) if isinstance(report, dict) else False,
    }


def _score_row(result: dict, question: dict) -> dict:
    """Attach per-row scoring: abstention, retrieval metrics, citation
    precision/recall, unsupported-claim rate, and latency/tokens.

    Citation precision = fraction of returned citations pointing to real repo
    files. Reference recall = fraction of reference files that appear in the
    citations. These are distinct from a raw "matches reference" ratio that
    penalizes returning extra valid evidence.
    """
    retrieval = _retrieval_metrics(result, question)
    verification = _verification_metrics(result)

    abstained = bool(result.get("abstained"))
    expected_abstain = bool(question.get("abstain_expected"))
    abstention_correct = abstained if expected_abstain else not abstained

    ref_paths = _relevant_paths(question)
    citations = [_citation_dict(c) for c in (result.get("citations") or [])]
    cited_paths = [c.get("path") for c in citations if c.get("path")]
    # Valid citation: path exists among indexed files for the repo. The
    # question's "repo" is a dataset key; map it to the real repository_id.
    repo_id = _repo_key_to_id(result.get("repo"))
    valid_paths = set(_indexed_paths(repo_id)) if repo_id else set()
    citation_precision = (
        sum(1 for p in cited_paths if p in valid_paths) / len(cited_paths)
        if cited_paths else 0.0
    )
    if ref_paths:
        reference_recall = len(set(cited_paths) & ref_paths) / len(ref_paths)
    else:
        reference_recall = 0.0  # no reference files (open-ended/misleading)

    # Unsupported-claim rate from verification (only D has a report).
    claims_total = verification["claims_total"]
    claims_unsupported = verification["claims_unsupported"]
    unsupported_rate = (claims_unsupported / claims_total) if claims_total else 0.0

    answer = result.get("answer") or ""
    has_answer = bool(answer.strip()) and not result.get("error")

    return {
        "question_id": result["question_id"],
        "category": result["category"],
        "repo": result["repo"],
        "architecture": result["architecture"],
        "error": result.get("error"),
        "has_answer": has_answer,
        "answer_chars": len(answer),
        "abstained": abstained,
        "abstention_expected": expected_abstain,
        "abstention_correct": abstention_correct,
        "retrieval_mode": result.get("retrieval_mode"),
        "retrieval_ms": result.get("retrieval_ms"),
        "generation_ms": result.get("generation_ms"),
        "wall_ms": result.get("wall_ms"),
        "context_chars": result.get("context_chars"),
        "input_tokens": result.get("input_tokens"),
        "output_tokens": result.get("output_tokens"),
        "total_tokens": result.get("total_tokens"),
        "retry_count": result.get("retry_count", 0),
        "claims_total": claims_total,
        "claims_supported": verification["claims_supported"],
        "claims_unsupported": claims_unsupported,
        "unsupported_claim_rate": round(unsupported_rate, 4),
        "citation_precision": round(citation_precision, 4),
        "reference_recall": round(reference_recall, 4),
        "recall_at_k": retrieval["recall_at_k"],
        "mrr": retrieval["mrr"],
        "retrieved_count": retrieval["retrieved_count"],
        "sufficient_evidence": result.get("sufficient_evidence"),
        "evidence_status": result.get("evidence_status"),
        "quality": result.get("quality"),
        "missing_entities": result.get("missing_entities", []),
        "incomplete_entities": result.get("incomplete_entities", []),
        "supported_entities": result.get("supported_entities", []),
        "blocking_claims": result.get("blocking_claims", []),
        "blocking_unsupported_claims": verification.get(
            "blocking_unsupported_claims", 0
        ),
        "has_blocking_unsupported_claims": verification.get(
            "has_blocking_unsupported_claims", False
        ),
        "retrieval_trace": result.get("retrieval_trace", []),
        "evidence_assessment": result.get("evidence_assessment"),
        "citations": [
            {"path": c.get("path"), "start_line": c.get("start_line"), "end_line": c.get("end_line")}
            for c in citations
        ],
        "answer": answer,
    }


def _repo_key_to_id(repo_key: str | None) -> str | None:
    """Map a dataset repo key ('fastapi'/'codeforge_ai') to its repository_id."""
    if not repo_key:
        return None
    for repo in REPOSITORIES.values():
        if repo["id"] == repo_key:
            return repo["id"]
    for key, repo in REPOSITORIES.items():
        if key == repo_key:
            return repo["id"]
    return None


_INDEXED_CACHE: dict[str, set[str]] = {}


def _indexed_paths(repo: str) -> set[str]:
    """Return the set of indexed file paths for a repo (cached)."""
    if repo in _INDEXED_CACHE:
        return _INDEXED_CACHE[repo]
    paths: set[str] = set()
    try:
        with get_connection() as conn:
            rows = conn.execute(
                "SELECT DISTINCT path FROM repository_search_documents WHERE repository_id=?",
                (repo,),
            ).fetchall()
        paths = {r[0] for r in rows}
    except Exception:
        paths = set()
    _INDEXED_CACHE[repo] = paths
    return paths


RESULTS_JSONL = Path(__file__).resolve().parent / "results" / "benchmark.jsonl"
RESULTS_CSV = Path(__file__).resolve().parent / "results" / "benchmark.csv"


def _row_is_complete(row: dict) -> bool:
    if row.get("error"):
        return False
    if row.get("abstained"):
        return True
    return bool((row.get("answer") or "").strip())


def _load_done(results_path: Path | None = None) -> set[tuple[str, str]]:
    done: set[tuple[str, str]] = set()
    path = results_path or RESULTS_JSONL
    if path.exists():
        with path.open("r", encoding="utf-8") as fh:
            for line in fh:
                line = line.strip()
                if not line:
                    continue
                try:
                    row = json.loads(line)
                    # Errored or empty non-abstained rows are not valid
                    # completions; leave them out so a resumable run retries them.
                    if not _row_is_complete(row):
                        continue
                    done.add((row["question_id"], row["architecture"]))
                except (json.JSONDecodeError, KeyError):
                    continue
    return done


def _append_results(
    rows: list[dict],
    results_path: Path | None = None,
) -> None:
    path = results_path or RESULTS_JSONL
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, default=str) + "\n")


def _rewrite_csv(results_path: Path | None = None) -> None:
    path = results_path or RESULTS_JSONL
    if not path.exists():
        return
    rows: list[dict] = []
    with path.open("r", encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    if not rows:
        return
    fieldnames = sorted({k for r in rows for k in r})
    csv_path = path.with_suffix(".csv")
    with csv_path.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


def _resolve_repository(repo_key: str) -> dict:
    """Resolve a dataset repo key ('fastapi'/'codeforge_ai') to its metadata."""
    if repo_key in REPOSITORIES:
        return REPOSITORIES[repo_key]
    for repo in REPOSITORIES.values():
        if repo["id"] == repo_key:
            return repo
    raise SystemExit(f"Unknown repository key: {repo_key}")


def run_benchmark(
    repository_id: str | None = None,
    architectures: list[str] | None = None,
    limit: int | None = None,
    offset: int = 0,
    question_ids: set[str] | None = None,
    results_jsonl: Path | None = None,
) -> dict:
    """Run benchmark rows, optionally filtered by repository/question IDs.

    Each question is executed against its own repository snapshot. Omitting
    ``repository_id`` runs both repositories; this keeps the full 100-question
    benchmark resumable without requiring per-repository invocations.
    """
    architectures = list(architectures or ARCHITECTURES)
    questions = load_questions()
    if repository_id:
        repo = _resolve_repository(repository_id)
        questions = [
            q for q in questions
            if q["repo"] in (repository_id, repo["id"])
        ]
    if question_ids is not None:
        wanted = set(question_ids)
        questions = [q for q in questions if q["id"] in wanted]
    if limit:
        questions = questions[offset: offset + limit]
    else:
        questions = questions[offset:]

    results_path = Path(results_jsonl) if results_jsonl else RESULTS_JSONL
    files_cache: dict[str, list[RepositoryFile]] = {}

    def files_for(repo_id: str) -> list[RepositoryFile]:
        if repo_id not in files_cache:
            repository_path = WORKSPACE / repo_id
            if not repository_path.is_dir():
                raise SystemExit(f"Repository snapshot not available: {repository_path}")
            files_cache[repo_id] = _repo_files(repo_id)
        return files_cache[repo_id]

    done = _load_done(results_path)

    # Determine which model is actually available for generation.
    llm_up = llm_available()

    new_rows: list[dict] = []
    total = 0
    for q in questions:
        repo = _resolve_repository(q["repo"])
        repo_id = repo["id"]
        repository_path = WORKSPACE / repo_id
        files = files_for(repo_id)
        for arch in architectures:
            key = (q["id"], arch)
            if key in done:
                continue
            if not llm_up and arch != "llm_only":
                # Without an LLM, retrieval-only architectures cannot synthesize;
                # record an explicit error rather than a fake answer.
                result = {
                    "question_id": q["id"],
                    "category": q["category"],
                    "repo": q["repo"],
                    "architecture": arch,
                    "architecture_label": ARCH_LABEL[arch],
                    "error": "LLM unavailable: retrieval-only architectures cannot synthesize without a model",
                }
            else:
                result = run_architecture(arch, q, repo_id, repository_path, files)
            scored = _score_row(result, q)
            scored["question"] = q["question"]
            scored["expected_answer"] = q["expected_answer"]
            scored["abstain_expected"] = q["abstain_expected"]
            scored["timestamp"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            new_rows.append(scored)
            total += 1
            if total % 10 == 0:
                _append_results(new_rows, results_path)
                _rewrite_csv(results_path)
                new_rows = []
                print(f"  progress: {total} new rows...", flush=True)
    if new_rows:
        _append_results(new_rows, results_path)
        _rewrite_csv(results_path)

    return {"questions": len(questions), "architectures": architectures, "new_rows": total}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", default=None,
                       help="fastapi repo id or codeforge_ai repo id (default: all)")
    parser.add_argument("--question-ids", default=None,
                       help="comma-separated question IDs (default: all)")
    parser.add_argument("--architectures", default=",".join(ARCHITECTURES))
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--results-jsonl", default=None,
                        help="append results to this JSONL instead of evaluation/results/benchmark.jsonl")
    args = parser.parse_args()

    architectures = [a for a in args.architectures.split(",") if a]
    unknown = set(architectures) - set(ARCHITECTURES)
    if unknown:
        parser.error(f"unknown architectures: {unknown}")
    question_ids = (
        {item.strip() for item in args.question_ids.split(",") if item.strip()}
        if args.question_ids else None
    )

    print(f"Repository: {args.repository or 'all'}")
    print(f"Architectures: {architectures}")
    print(f"Model: {settings.llm_model} (provider: {settings.llm_provider})")
    summary = run_benchmark(
        args.repository,
        architectures,
        args.limit,
        args.offset,
        question_ids,
        Path(args.results_jsonl) if args.results_jsonl else None,
    )
    print(f"Done. new rows: {summary['new_rows']}")
    results_path = Path(args.results_jsonl) if args.results_jsonl else RESULTS_JSONL
    print(f"Results: {results_path} and {results_path.with_suffix('.csv')}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
