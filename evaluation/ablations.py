"""Ablation study (Phase 6 §5): isolate each pipeline component.

Variants (same questions/model, same retrieval corpus):
  full_adaptive_verified   D: hybrid retrieval + synthesize + verify + retries
  hybrid_no_verify         hybrid retrieval + synthesize (no verify/retries)
  semantic_only            semantic retrieval + synthesize (no lexical/verify/retry)
  lexical_only             lexical retrieval + synthesize (no semantic/verify/retry)
  llm_only                 no retrieval (baseline)

This separates the contribution of:
  - semantic retrieval   (semantic_only vs lexical_only vs hybrid_no_verify)
  - keyword retrieval    (lexical_only vs semantic_only vs hybrid_no_verify)
  - claim verification   (hybrid_no_verify vs full_adaptive_verified)
  - adaptive retries     (hybrid_no_verify vs full_adaptive_verified)

Results are written incrementally and resumable, like the main benchmark.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluation.benchmark import (  # noqa: E402
    _citation_dict,
    _indexed_paths,
    _lexical_only_retrieval,
    _resolve_repository,
    _retrieval_metrics,
    _score_row,
    _synthesize,
    _semantic_only_retrieval,
    _verification_metrics,
    run_architecture,
)
from evaluation.dataset import REPOSITORIES, load_questions  # noqa: E402
from app.services.ai_provider import generate_answer, llm_available  # noqa: E402
from app.services.embedding_indexer import retrieve_hybrid  # noqa: E402
from app.services.file_storage import list_files  # noqa: E402
from app.services.repository_service import WORKSPACE  # noqa: E402
from app.agents.rag_graph import run_rag_graph  # noqa: E402

ABLATIONS = [
    "llm_only",
    "semantic_only",
    "lexical_only",
    "hybrid_no_verify",
    "full_adaptive_verified",
]
ABL_LABEL = {
    "llm_only": "Baseline: LLM-only (no retrieval)",
    "semantic_only": "Ablate: semantic retrieval only (no keyword/verify/retry)",
    "lexical_only": "Ablate: lexical retrieval only (no semantic/verify/retry)",
    "hybrid_no_verify": "Ablate: hybrid retrieval + synthesize (no verify/retry)",
    "full_adaptive_verified": "Full: adaptive hybrid + verification + retries",
}

RESULTS_JSONL = Path(__file__).resolve().parent / "results" / "ablations.jsonl"
RESULTS_CSV = Path(__file__).resolve().parent / "results" / "ablations.csv"


def _run_variant(
    variant: str,
    question: dict,
    repository_id: str,
    repository_path: Path,
    files: list,
) -> dict:
    started = time.perf_counter()
    result: dict[str, Any] = {
        "question_id": question["id"],
        "category": question["category"],
        "repo": question["repo"],
        "variant": variant,
        "architecture": variant,  # _score_row reads this key
        "error": None,
    }
    try:
        if variant == "llm_only":
            r = run_architecture("llm_only", question, repository_id, repository_path, files)
            result.update({k: r.get(k) for k in (
                "answer", "citations", "retrieval_mode", "retrieval_ms", "generation_ms",
                "context_chars", "input_tokens", "output_tokens", "total_tokens",
                "retry_count", "sufficient_evidence", "abstained", "verification_report",
            )})
        elif variant == "semantic_only":
            mode, cites = _semantic_only_retrieval(repository_id, repository_path, files, question["question"])
            syn = _synthesize(question["question"], cites)
            result.update({
                "answer": syn["answer"], "citations": syn["citations"],
                "retrieval_mode": mode, "retrieval_ms": 0.0, "generation_ms": syn["generation_ms"],
                "context_chars": syn["context_chars"], "input_tokens": syn["input_tokens"],
                "output_tokens": syn["output_tokens"], "total_tokens": syn["total_tokens"],
                "retry_count": 0, "sufficient_evidence": None, "abstained": False,
                "verification_report": None,
            })
        elif variant == "lexical_only":
            mode, cites = _lexical_only_retrieval(repository_id, repository_path, files, question["question"])
            syn = _synthesize(question["question"], cites)
            result.update({
                "answer": syn["answer"], "citations": syn["citations"],
                "retrieval_mode": mode, "retrieval_ms": 0.0, "generation_ms": syn["generation_ms"],
                "context_chars": syn["context_chars"], "input_tokens": syn["input_tokens"],
                "output_tokens": syn["output_tokens"], "total_tokens": syn["total_tokens"],
                "retry_count": 0, "sufficient_evidence": None, "abstained": False,
                "verification_report": None,
            })
        elif variant == "hybrid_no_verify":
            mode, cites = retrieve_hybrid(repository_id, repository_path, files, question["question"])
            syn = _synthesize(question["question"], cites)
            result.update({
                "answer": syn["answer"], "citations": syn["citations"],
                "retrieval_mode": mode, "retrieval_ms": 0.0, "generation_ms": syn["generation_ms"],
                "context_chars": syn["context_chars"], "input_tokens": syn["input_tokens"],
                "output_tokens": syn["output_tokens"], "total_tokens": syn["total_tokens"],
                "retry_count": 0, "sufficient_evidence": None, "abstained": False,
                "verification_report": None,
            })
        elif variant == "full_adaptive_verified":
            r = run_architecture("adaptive_hybrid_verified", question, repository_id, repository_path, files)
            result.update({k: r.get(k) for k in (
                "answer", "citations", "retrieval_mode", "retrieval_ms", "generation_ms",
                "context_chars", "input_tokens", "output_tokens", "total_tokens",
                "retry_count", "sufficient_evidence", "abstained", "verification_report",
                "retrieval_trace", "evidence_assessment", "quality", "missing_entities",
                "incomplete_entities", "blocking_claims", "supported_entities",
            )})
        else:
            raise ValueError(variant)
    except Exception as exc:
        result["error"] = f"{type(exc).__name__}: {exc}"
    result["wall_ms"] = round((time.perf_counter() - started) * 1000, 3)
    return result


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
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                try:
                    r = json.loads(line)
                    # Errored or empty non-abstained rows are not valid
                    # completions; retry them.
                    if not _row_is_complete(r):
                        continue
                    done.add((r["question_id"], r["variant"]))
                except (json.JSONDecodeError, KeyError):
                    continue
    return done


def run_ablations(
    repository_id: str | None = None,
    limit: int | None = None,
    offset: int = 0,
    question_ids: set[str] | None = None,
    results_jsonl: Path | None = None,
) -> dict:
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
    questions = questions[offset: (offset + limit) if limit else None]
    results_path = Path(results_jsonl) if results_jsonl else RESULTS_JSONL
    csv_path = results_path.with_suffix(".csv")
    done = _load_done(results_path)

    files_cache: dict[str, list] = {}

    def files_for(repo_id: str) -> list:
        if repo_id not in files_cache:
            repository_path = WORKSPACE / repo_id
            if not repository_path.is_dir():
                raise SystemExit(f"Repository snapshot not available: {repository_path}")
            files_cache[repo_id] = list_files(repo_id)
        return files_cache[repo_id]

    new_rows: list[dict] = []
    total = 0
    for q in questions:
        repo = _resolve_repository(q["repo"])
        repo_id = repo["id"]
        repository_path = WORKSPACE / repo_id
        files = files_for(repo_id)
        for variant in ABLATIONS:
            if (q["id"], variant) in done:
                continue
            result = _run_variant(variant, q, repo_id, repository_path, files)
            scored = _score_row(result, q)
            scored["variant"] = variant
            scored["variant_label"] = ABL_LABEL[variant]
            scored["question"] = q["question"]
            scored["expected_answer"] = q["expected_answer"]
            scored["abstain_expected"] = q["abstain_expected"]
            scored["timestamp"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            new_rows.append(scored)
            total += 1
            if total % 20 == 0:
                results_path.parent.mkdir(parents=True, exist_ok=True)
                with results_path.open("a", encoding="utf-8") as fh:
                    for r in new_rows:
                        fh.write(json.dumps(r, default=str) + "\n")
                new_rows = []
                print(f"  ablation progress: {total} new rows...", flush=True)
    if new_rows:
        results_path.parent.mkdir(parents=True, exist_ok=True)
        with results_path.open("a", encoding="utf-8") as fh:
            for r in new_rows:
                fh.write(json.dumps(r, default=str) + "\n")
    # rewrite CSV
    if results_path.exists():
        rows = [json.loads(l) for l in results_path.read_text(encoding="utf-8").splitlines() if l.strip()]
        if rows:
            fields = sorted({k for r in rows for k in r})
            import csv
            with csv_path.open("w", encoding="utf-8", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
                w.writeheader()
                for r in rows:
                    w.writerow(r)
    return {"questions": len(questions), "variants": ABLATIONS, "new_rows": total}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", default=None,
                       help="fastapi repo id or codeforge_ai repo id (default: all)")
    parser.add_argument("--question-ids", default=None,
                       help="comma-separated question IDs (default: all)")
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--offset", type=int, default=0)
    parser.add_argument("--results-jsonl", default=None,
                        help="append results to this JSONL instead of evaluation/results/ablations.jsonl")
    args = parser.parse_args()
    print(f"Ablations on repository {args.repository or 'all'}")
    question_ids = (
        {item.strip() for item in args.question_ids.split(",") if item.strip()}
        if args.question_ids else None
    )
    summary = run_ablations(
        args.repository,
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
