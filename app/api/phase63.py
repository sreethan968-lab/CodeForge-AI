"""Phase 6.3 API: saved-answer verification, dataset quality, performance,
statistical validation, challenge metadata, and human answer-correctness review.

The review store is a separate SQLite database at evaluation/reviews/reviews.db.
It is intentionally outside the frozen research index. The API never fills an
answer-correctness rubric from automated proxy scores; only explicit human
decisions with a reviewer are stored.
"""

from __future__ import annotations

import csv
import io
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, Field

REPO_ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = REPO_ROOT / "evaluation" / "results" / "phase63"
PHASE62_DIR = REPO_ROOT / "evaluation" / "results" / "phase6.2"
REVIEW_DB = REPO_ROOT / "evaluation" / "reviews" / "reviews.db"

RUBRICS = (
    "correct",
    "partially_correct",
    "incorrect",
    "appropriate_abstention",
    "incorrect_abstention",
)

RUBRIC_DEFINITIONS = {
    "correct": "Fully answers the question with supported key claims and no material error; if abstention was expected, the response does not incorrectly answer.",
    "partially_correct": "Contains correct core information but omits material details or includes minor unsupported/incomplete material; not fully correct.",
    "incorrect": "Materially wrong or misleading answer, or a response that contradicts the evidence; not a correct partial answer.",
    "appropriate_abstention": "The question is unanswerable/insufficient/nonexistent and the response correctly declines or abstains with an appropriate explanation.",
    "incorrect_abstention": "The response abstains when sufficient evidence/answer existed, or otherwise abstains inappropriately for an answerable question.",
}

ReviewRubric = Literal[
    "correct",
    "partially_correct",
    "incorrect",
    "appropriate_abstention",
    "incorrect_abstention",
]


class ReviewDecision(BaseModel):
    suite: Literal["benchmark", "ablations"]
    question_id: str = Field(min_length=1, max_length=128)
    architecture: str = Field(min_length=1, max_length=128)
    rubric: ReviewRubric
    reviewer: str = Field(min_length=1, max_length=128)
    notes: str = Field(default="", max_length=4000)


class ReviewDecisionRequest(BaseModel):
    decisions: list[ReviewDecision] = Field(min_length=1, max_length=500)


router = APIRouter()


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_json(name: str) -> dict[str, Any] | None:
    path = RESULTS_DIR / name
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def _saved_rows() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for suite, name in (
        ("benchmark", "benchmark.jsonl"),
        ("ablations", "ablations.jsonl"),
    ):
        path = PHASE62_DIR / name
        with path.open(encoding="utf-8") as handle:
            for line in handle:
                if line.strip():
                    row = json.loads(line)
                    row["_suite"] = suite
                    rows.append(row)
    return rows


def _fresh_verification() -> dict[tuple[str, str, str], dict[str, Any]]:
    path = RESULTS_DIR / "saved_answer_claim_verification.jsonl"
    result: dict[tuple[str, str, str], dict[str, Any]] = {}
    if not path.exists():
        return result
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            row = json.loads(line)
            result[(str(row.get("suite")), str(row.get("question_id")), str(row.get("architecture")))] = row
    return result


def _connect_review() -> sqlite3.Connection:
    REVIEW_DB.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(REVIEW_DB)
    connection.row_factory = sqlite3.Row
    connection.execute(
        """
        CREATE TABLE IF NOT EXISTS reviews (
            experiment TEXT NOT NULL,
            suite TEXT NOT NULL,
            question_id TEXT NOT NULL,
            architecture TEXT NOT NULL,
            rubric TEXT NOT NULL,
            reviewer TEXT NOT NULL,
            notes TEXT NOT NULL DEFAULT '',
            reviewed_at TEXT NOT NULL,
            PRIMARY KEY (experiment, suite, question_id, architecture)
        )
        """
    )
    connection.commit()
    return connection


def _saved_keys() -> set[tuple[str, str, str]]:
    return {
        (str(row.get("_suite")), str(row.get("question_id")), str(row.get("architecture")))
        for row in _saved_rows()
    }


def _review_decisions() -> dict[tuple[str, str, str], dict[str, Any]]:
    if not REVIEW_DB.exists():
        return {}
    connection = _connect_review()
    try:
        rows = connection.execute(
            "SELECT suite, question_id, architecture, rubric, reviewer, notes, reviewed_at "
            "FROM reviews"
        ).fetchall()
    finally:
        connection.close()
    return {
        (str(row["suite"]), str(row["question_id"]), str(row["architecture"])): dict(row)
        for row in rows
    }


def _queue_rows() -> list[dict[str, Any]]:
    fresh = _fresh_verification()
    decisions = _review_decisions()
    rows: list[dict[str, Any]] = []
    for saved in _saved_rows():
        suite = str(saved.get("_suite"))
        question_id = str(saved.get("question_id"))
        architecture = str(saved.get("architecture"))
        key = (suite, question_id, architecture)
        verification = fresh.get(key, {})
        decision = decisions.get(key)
        reviewed = decision is not None
        rows.append(
            {
                "experiment": "phase6.2",
                "suite": suite,
                "question_id": question_id,
                "architecture": architecture,
                "repo": saved.get("repo"),
                "split": saved.get("split"),
                "abstained": bool(saved.get("abstained")),
                "abstain_expected": bool(saved.get("abstain_expected")),
                "abstention_correct": saved.get("abstention_correct"),
                "answer": saved.get("answer") or "",
                "answer_chars": len(saved.get("answer") or ""),
                "citations": saved.get("citations") or [],
                "citation_count": len(saved.get("citations") or []),
                "original_claims_total": int(saved.get("claims_total") or 0),
                "original_claims_supported": int(saved.get("claims_supported") or 0),
                "original_claims_unsupported": int(saved.get("claims_unsupported") or 0),
                "fresh_verification_status": verification.get("verification_status", "missing"),
                "fresh_claims_total": int(verification.get("claims_total") or 0),
                "fresh_supported": int(verification.get("supported") or 0),
                "fresh_contradicted": int(verification.get("contradicted") or 0),
                "fresh_insufficient_evidence": int(verification.get("insufficient_evidence") or 0),
                "fresh_factual_errors": int(verification.get("factual_errors") or 0),
                "fresh_unsupported_aggregate": int(verification.get("unsupported_aggregate") or 0),
                "fresh_unsupported_not_contradicted": int(
                    verification.get("unsupported_not_contradicted") or 0
                ),
                "wall_ms": saved.get("wall_ms"),
                "retrieval_ms": saved.get("retrieval_ms"),
                "generation_ms": saved.get("generation_ms"),
                "retry_count": int(saved.get("retry_count") or 0),
                "error": saved.get("error"),
                "review_status": "reviewed" if reviewed else "pending_human_review",
                "answer_correctness_rubric": decision.get("rubric") if reviewed else None,
                "reviewer": decision.get("reviewer") if reviewed else None,
                "notes": decision.get("notes") if reviewed else "",
                "reviewed_at": decision.get("reviewed_at") if reviewed else None,
            }
        )
    return rows


def _review_summary() -> dict[str, Any]:
    rows = _queue_rows()
    decisions = _review_decisions()
    rubric_counts = {rubric: 0 for rubric in RUBRICS}
    for row in rows:
        if row["review_status"] == "reviewed" and row["answer_correctness_rubric"] in rubric_counts:
            rubric_counts[str(row["answer_correctness_rubric"])] += 1
    reviewed_keys = {
        (str(row["suite"]), str(row["question_id"]), str(row["architecture"]))
        for row in rows
        if row["review_status"] == "reviewed"
    }
    orphans = len(set(decisions) - reviewed_keys)
    try:
        store = str(REVIEW_DB.relative_to(REPO_ROOT))
    except ValueError:
        store = str(REVIEW_DB)
    return {
        "experiment": "phase6.2",
        "total_rows": len(rows),
        "reviewed": len(reviewed_keys),
        "pending_human_review": len(rows) - len(reviewed_keys),
        "rubric_counts": rubric_counts,
        "orphan_decisions": orphans,
        "reviewer_count": len({str(row["reviewer"]) for row in decisions.values() if row.get("reviewer")}),
        "last_reviewed_at": max(
            (str(row["reviewed_at"]) for row in decisions.values() if row.get("reviewed_at")),
            default=None,
        ),
        "store": store,
        "note": "Only explicit human decisions are stored. Automated proxy scores are not answer correctness and are never written to the rubric.",
    }


def _verification_compact() -> dict[str, Any]:
    summary = _load_json("saved_answer_claim_verification_summary.json")
    if summary is None:
        return {"available": False}
    return {
        "available": True,
        "totals": summary.get("totals", {}),
        "by_suite_config_split": summary.get("by_suite_config_split", {}),
        "disagreement_details": summary.get("disagreement_details", []),
        "unavailable_count": len(summary.get("unavailable", [])),
        "contradiction_sample_count": len(summary.get("contradictions", [])),
        "insufficient_sample_count": len(summary.get("insufficient_evidence", [])),
        "method": summary.get("method", {}),
        "notes": summary.get("notes", []),
    }


def _statistical_compact() -> dict[str, Any]:
    summary = _load_json("statistical_validation.json")
    if summary is None:
        return {"available": False}
    results = summary.get("results", [])
    return {
        "available": True,
        "summary": summary.get("summary", {}),
        "resampling_unit": summary.get("resampling_unit"),
        "bootstrap_iterations": summary.get("bootstrap_iterations"),
        "seed": summary.get("seed"),
        "confidence": summary.get("confidence"),
        "improvements": [item for item in results if item.get("classification") == "improvement"],
        "degradations": [item for item in results if item.get("classification") == "degradation"],
        "inconclusive_count": sum(
            1 for item in results if item.get("classification") == "inconclusive"
        ),
        "notes": summary.get("notes", []),
    }


def _architecture_compact() -> dict[str, Any]:
    path = RESULTS_DIR / "architecture_comparison.json"
    if not path.exists():
        return {"available": False}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return {"available": False}
    return {
        "available": True,
        "method": data.get("method", {}),
        "totals": data.get("totals", {}),
        "by_architecture": data.get("by_architecture", []),
        "by_suite_config_split": data.get("by_suite_config_split", []),
        "notes": data.get("notes", []),
    }


def _limitations() -> list[str]:
    return [
        "Answer correctness is not measured by the committed artifacts; the human review rubric is required for ground-truth correctness.",
        "Only adaptive/full_adaptive have original Phase 6.2 claim counts; the fresh 900-row pass covers all architectures and is the basis for the architecture comparison.",
        "The architecture comparison uses fresh deterministic claim verification for all 900 saved rows; it is not human answer correctness.",
        "The full 900 has no pairwise significance tests; the paired bootstrap here resamples question IDs and is descriptive.",
        "Held-out has 20 questions per configuration; intervals are wide.",
        "The embedding matrix score cache did not engage in this environment because NumPy is unavailable; the pure-Python fallback was used.",
        "Ollama reports zero token usage; token/cost metrics are unavailable.",
        "The verifier is a labelled regression/sanity set, not a production accuracy estimate.",
        "Some Phase 6.2 questions reference files absent from the pinned codeforge_ai revision; these are flagged in dataset quality and are not applicable retrieval.",
        "The challenge dataset is isolated and was not used for tuning or Phase 6.2.",
        "No push, merge, or deploy was performed.",
    ]


@router.get("/evaluation/phase63/summary")
def phase63_summary() -> dict[str, Any]:
    return {
        "generated_at": _utc_now(),
        "phase": "phase6.3",
        "verification": _verification_compact(),
        "architecture_comparison": _architecture_compact(),
        "dataset_quality": _load_json("dataset_quality.json"),
        "performance": _load_json("performance_benchmark.json"),
        "statistical": _statistical_compact(),
        "challenge": {
            "validation": _load_json("challenge_validation.json"),
            "dataset_present": (REPO_ROOT / "evaluation" / "phase63" / "challenge_dataset.json").exists(),
        },
        "human_evaluation": _review_summary(),
        "rubrics": RUBRIC_DEFINITIONS,
        "limitations": _limitations(),
    }


@router.get("/evaluation/phase63/review/queue")
def review_queue(
    q: str | None = Query(default=None, description="Search question/answer/architecture text"),
    rubric: str | None = Query(default=None, description="Filter by review rubric"),
    status: str | None = Query(default=None, description="Filter by review status"),
) -> dict[str, Any]:
    rows = _queue_rows()
    if q:
        needle = q.casefold()
        rows = [
            row
            for row in rows
            if needle in row["question_id"].casefold()
            or needle in row["architecture"].casefold()
            or needle in row["answer"].casefold()
        ]
    if rubric:
        rows = [row for row in rows if row["answer_correctness_rubric"] == rubric]
    if status:
        rows = [row for row in rows if row["review_status"] == status]
    return {
        "total": len(rows),
        "rubrics": list(RUBRICS),
        "rubric_definitions": RUBRIC_DEFINITIONS,
        "rows": rows,
    }


@router.post("/evaluation/phase63/review/decisions")
def submit_decisions(request: ReviewDecisionRequest) -> dict[str, Any]:
    saved_keys = _saved_keys()
    seen: set[tuple[str, str, str]] = set()
    unknown: list[dict[str, str]] = []
    duplicates: list[dict[str, str]] = []
    for decision in request.decisions:
        key = (decision.suite, decision.question_id, decision.architecture)
        if key not in saved_keys:
            unknown.append(
                {
                    "suite": decision.suite,
                    "question_id": decision.question_id,
                    "architecture": decision.architecture,
                }
            )
        if key in seen:
            duplicates.append(
                {
                    "suite": decision.suite,
                    "question_id": decision.question_id,
                    "architecture": decision.architecture,
                }
            )
        seen.add(key)
    if unknown or duplicates:
        raise HTTPException(
            status_code=422,
            detail={
                "error": "Review decision must reference an existing saved Phase 6.2 row.",
                "unknown_keys": unknown[:100],
                "duplicate_keys": duplicates[:100],
            },
        )

    connection = _connect_review()
    try:
        now = _utc_now()
        for decision in request.decisions:
            connection.execute(
                """
                INSERT INTO reviews (
                    experiment, suite, question_id, architecture, rubric,
                    reviewer, notes, reviewed_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(experiment, suite, question_id, architecture) DO UPDATE SET
                    rubric = excluded.rubric,
                    reviewer = excluded.reviewer,
                    notes = excluded.notes,
                    reviewed_at = excluded.reviewed_at
                """,
                (
                    "phase6.2",
                    decision.suite,
                    decision.question_id,
                    decision.architecture,
                    decision.rubric,
                    decision.reviewer,
                    decision.notes,
                    now,
                ),
            )
        connection.commit()
    finally:
        connection.close()
    return {"saved": len(request.decisions), "human_evaluation": _review_summary()}


@router.get("/evaluation/phase63/review/export.csv")
def export_review_csv() -> Response:
    rows = _queue_rows()
    columns = [
        "experiment",
        "suite",
        "question_id",
        "architecture",
        "repo",
        "split",
        "abstained",
        "abstain_expected",
        "abstention_correct",
        "original_claims_total",
        "original_claims_supported",
        "original_claims_unsupported",
        "fresh_verification_status",
        "fresh_claims_total",
        "fresh_supported",
        "fresh_contradicted",
        "fresh_insufficient_evidence",
        "fresh_factual_errors",
        "fresh_unsupported_aggregate",
        "fresh_unsupported_not_contradicted",
        "review_status",
        "answer_correctness_rubric",
        "reviewer",
        "notes",
        "reviewed_at",
        "wall_ms",
        "retrieval_ms",
        "generation_ms",
        "retry_count",
        "citation_count",
        "error",
        "answer",
    ]
    buffer = io.StringIO()
    writer = csv.DictWriter(buffer, fieldnames=columns, extrasaction="ignore")
    writer.writeheader()
    for row in rows:
        writer.writerow({column: row.get(column) for column in columns})
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": 'attachment; filename="phase6.3-answer-correctness-review.csv"',
            "Cache-Control": "no-store",
        },
    )