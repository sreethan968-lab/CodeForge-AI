"""Phase 6.3 dataset-quality analysis.

Reads the existing 100-question dataset and the committed 900-row Phase 6.2
results. It does not modify the dataset, splits, or Phase 6.2 results.

Categories:
  applicable_retrieval      non-empty relevant_files and not an expected abstention
  empty_reference_files     no relevant_files
  ambiguous                 category == ambiguous
  nonexistent_symbol        expected abstention for a nonexistent symbol/module
  incomplete_ground_truth   empty reference files and a non-abstention, open/
                           misleading answer without a pinned reference file
  concise_expected_answer   expected_answer shorter than 120 characters (observation)

Retrieval metrics are reported separately for applicable and quality-flagged
questions. The historical Phase 6.2 rows are not changed.
"""

from __future__ import annotations

import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from evaluation.dataset import REPOSITORIES, load_corrections, load_questions  # noqa: E402
from app.services.file_storage import list_files  # noqa: E402


def mean(values: list[float]) -> float | None:
    clean = [float(value) for value in values if value is not None]
    return round(sum(clean) / len(clean), 6) if clean else None


def rate(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 6) if denominator else None


def metric(rows: list[dict[str, Any]], key: str) -> float | None:
    return mean([row.get(key) for row in rows])


def coverage(rows: list[dict[str, Any]]) -> float | None:
    return rate(sum(1 for row in rows if row.get("citations")), len(rows))


def classify(question: dict[str, Any]) -> dict[str, bool]:
    relevant = bool(question.get("relevant_files"))
    abstain_expected = bool(question.get("abstain_expected"))
    category = question.get("category")
    expected = (question.get("expected_answer") or "").strip()
    evidence = (question.get("evidence") or "").lower()
    nonexistent = abstain_expected and (
        category == "nonexistent"
        or "does not exist" in expected.lower()
        or "cannot be found" in expected.lower()
        or "no such" in evidence
    )
    empty_reference = not relevant
    incomplete = empty_reference and not nonexistent and not abstain_expected
    return {
        "applicable_retrieval": relevant and not abstain_expected,
        "empty_reference_files": empty_reference,
        "ambiguous": category == "ambiguous",
        "nonexistent_symbol": nonexistent,
        "incomplete_ground_truth": incomplete,
        "concise_expected_answer": len(expected) < 120,
        "corrected": question.get("id") == "cu-002",
    }


def main() -> int:
    questions = load_questions()
    corrections_payload = load_corrections()
    correction_entries = (
        corrections_payload.get("corrections", [])
        if isinstance(corrections_payload, dict)
        else corrections_payload
    )
    correction_ids = sorted(
        {
            str(entry.get("question_id") or entry.get("correction_id"))
            for entry in correction_entries
        }
    )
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

    question_map = {question["id"]: question for question in questions}
    flags = {question["id"]: classify(question) for question in questions}

    files_by_repo = {
        name: {item.path for item in list_files(repo["id"])}
        for name, repo in REPOSITORIES.items()
    }
    missing_by_question: dict[str, list[str]] = {}
    for question in questions:
        missing = []
        for reference in question.get("relevant_files") or []:
            path = reference.get("path") if isinstance(reference, dict) else str(reference)
            if path and path not in files_by_repo.get(question["repo"], set()):
                missing.append(path)
        if missing:
            missing_by_question[question["id"]] = missing
            flags[question["id"]]["missing_pinned_files"] = True
            flags[question["id"]]["applicable_retrieval"] = False
            flags[question["id"]]["incomplete_ground_truth"] = True

    applicable_ids = {qid for qid, flag in flags.items() if flag["applicable_retrieval"]}
    flagged_ids = set(question_map) - applicable_ids

    def subset(rows_for_filter: list[dict[str, Any]], ids: set[str]) -> list[dict[str, Any]]:
        return [row for row in rows_for_filter if row.get("question_id") in ids]

    def metrics(subset_rows: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "rows": len(subset_rows),
            "questions": len({row.get("question_id") for row in subset_rows}),
            "reference_recall_mean": metric(subset_rows, "reference_recall"),
            "recall_at_k_mean": metric(subset_rows, "recall_at_k"),
            "mrr_mean": metric(subset_rows, "mrr"),
            "citation_precision_mean": metric(subset_rows, "citation_precision"),
            "citation_coverage": coverage(subset_rows),
            "abstention_accuracy": metric(subset_rows, "abstention_correct"),
            "unsupported_claim_rate": metric(subset_rows, "unsupported_claim_rate"),
            "wall_ms_mean": metric(subset_rows, "wall_ms"),
            "retry_count_mean": metric(subset_rows, "retry_count"),
        }

    applicable_rows = subset(rows, applicable_ids)
    flagged_rows = subset(rows, flagged_ids)
    by_architecture: dict[str, dict[str, dict[str, Any]]] = {}
    for architecture in sorted({row.get("architecture") for row in rows}):
        arch_rows = [row for row in rows if row.get("architecture") == architecture]
        by_architecture[architecture] = {
            "applicable_retrieval": metrics(subset(arch_rows, applicable_ids)),
            "quality_flagged": metrics(subset(arch_rows, flagged_ids)),
        }

    categories: dict[str, list[str]] = defaultdict(list)
    for question in questions:
        flags_for_question = flags[question["id"]]
        if flags_for_question["applicable_retrieval"]:
            categories["applicable_retrieval"].append(question["id"])
        if flags_for_question["empty_reference_files"]:
            categories["empty_reference_files"].append(question["id"])
        if flags_for_question["ambiguous"]:
            categories["ambiguous"].append(question["id"])
        if flags_for_question["nonexistent_symbol"]:
            categories["nonexistent_symbol"].append(question["id"])
        if flags_for_question["incomplete_ground_truth"]:
            categories["incomplete_ground_truth"].append(question["id"])
        if flags_for_question.get("missing_pinned_files"):
            categories["missing_pinned_files"].append(question["id"])
        if flags_for_question["concise_expected_answer"]:
            categories["concise_expected_answer"].append(question["id"])

    summary = {
        "generated_at": "2026-12-20T00:00:00Z",
        "phase": "phase6.3",
        "source_dataset": "evaluation/dataset.py (100 questions)",
        "source_results": "evaluation/results/phase6.2 (900 rows)",
        "questions_total": len(questions),
        "rows_total": len(rows),
        "corrections": {
            "count": len(correction_entries),
            "ids": correction_ids,
            "version": corrections_payload.get("version") if isinstance(corrections_payload, dict) else None,
            "policy": corrections_payload.get("policy") if isinstance(corrections_payload, dict) else None,
            "note": "Original dataset entries are never mutated. cu-002 is corrected only when a runner opts in with apply_corrections=True; historical rows are preserved.",
        },
        "category_counts": {key: len(value) for key, value in sorted(categories.items())},
        "categories": {key: sorted(value) for key, value in sorted(categories.items())},
        "missing_pinned_file_paths": missing_by_question,
        "pinned_revisions": {
            "codeforge_ai": {
                "repository_id": REPOSITORIES["codeforge_ai"]["id"],
                "head_commit": "6aed227442cafa09c738bbe73d470938f4fef2df",
                "indexed_files": 132,
            },
            "fastapi": {
                "repository_id": REPOSITORIES["fastapi"]["id"],
                "head_commit": "0f7b6fd38a70f53680cc4b78123873c41c6ae04a",
                "indexed_files": 3291,
            },
        },
        "overall": {
            "applicable_retrieval": metrics(applicable_rows),
            "quality_flagged": metrics(flagged_rows),
        },
        "by_architecture": by_architecture,
        "notes": [
            "applicable_retrieval requires non-empty relevant_files, all referenced paths present in the pinned index, and abstain_expected=False.",
            "nonexistent_symbol rows have explicit absence ground truth and expected abstention; they are not incomplete answers.",
            "incomplete_ground_truth includes non-abstention questions with empty reference files/open misleading answers and questions whose referenced paths are absent from the pinned revision.",
            "missing_pinned_files are paths in the working tree/newer commits but not in the pinned 132-file codeforge_ai index; historical rows are preserved and not treated as applicable retrieval.",
            "concise_expected_answer is an observation (<120 characters), not automatically an incomplete label.",
            "Phase 6.2 rows, datasets, splits, frozen indexes, and checkpoints are unchanged.",
        ],
    }
    out_dir = REPO_ROOT / "evaluation" / "results" / "phase63"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "dataset_quality.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )

    lines = [
        "# Phase 6.3 Dataset Quality",
        "",
        f"- Questions: {len(questions)}; rows: {len(rows)} (400 benchmark + 500 ablation).",
        f"- Corrections: {summary['corrections']['count']} ({', '.join(summary['corrections']['ids'])}); version {summary['corrections']['version']}. cu-002 remains versioned and historical rows are preserved.",
        "",
        "## Counts",
        "",
        "| Category | Questions |",
        "|---|---:|",
    ]
    for key in sorted(summary["category_counts"]):
        lines.append(f"| {key} | {summary['category_counts'][key]} |")
    lines.extend([
        "",
        "## Applicable versus quality-flagged retrieval metrics",
        "",
        "| Scope | Rows | Questions | Ref. recall | Recall@K | MRR | Cit. precision | Cit. coverage | Abs. accuracy | Unsupp. claim rate | Wall ms | Mean retries |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for label, key in (
        ("Applicable retrieval", "applicable_retrieval"),
        ("Quality-flagged", "quality_flagged"),
    ):
        values = summary["overall"][key]
        lines.append(
            f"| {label} | {values['rows']} | {values['questions']} | {values['reference_recall_mean']} | "
            f"{values['recall_at_k_mean']} | {values['mrr_mean']} | {values['citation_precision_mean']} | "
            f"{values['citation_coverage']} | {values['abstention_accuracy']} | "
            f"{values['unsupported_claim_rate']} | {values['wall_ms_mean']} | {values['retry_count_mean']} |"
        )
    lines.extend([
        "",
        "## By architecture",
        "",
        "| Architecture | Scope | Rows | Questions | Ref. recall | Recall@K | MRR | Cit. precision | Cit. coverage | Abs. accuracy | Unsupp. claim rate |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ])
    for architecture, scopes in by_architecture.items():
        for label, values in scopes.items():
            lines.append(
                f"| {architecture} | {label} | {values['rows']} | {values['questions']} | "
                f"{values['reference_recall_mean']} | {values['recall_at_k_mean']} | {values['mrr_mean']} | "
                f"{values['citation_precision_mean']} | {values['citation_coverage']} | "
                f"{values['abstention_accuracy']} | {values['unsupported_claim_rate']} |"
            )
    lines.extend([
        "",
        "## Category lists",
        "",
    ])
    for key in sorted(summary["categories"]):
        lines.append(f"### {key} ({len(summary['categories'][key])})")
        lines.extend(f"- `{question_id}`" for question_id in summary["categories"][key])
        lines.append("")
    lines.extend([
        "## Missing pinned file references",
        "",
        "| Question | Repo | Missing paths |",
        "|---|---|---|",
    ])
    for question_id, paths in sorted(summary["missing_pinned_file_paths"].items()):
        lines.append(f"| `{question_id}` | {question_map[question_id]['repo']} | {', '.join(paths)} |")
    lines.extend([
        "",
        "## Interpretation and limitations",
        "",
        "- The 14 nonexistent-symbol questions have explicit absence ground truth and expected abstention; they are not incomplete answers.",
        f"- The {summary['category_counts'].get('incomplete_ground_truth', 0)} incomplete-ground-truth questions are the 8 non-abstention empty-reference open/misleading questions plus 6 questions whose referenced paths are absent from the pinned 132-file codeforge_ai index.",
        "- Concise expected answers (<120 chars) are not automatically incomplete; they are listed for review.",
        "- Retrieval metrics for flagged questions include expected abstentions/no-reference/missing-file cases and are not comparable to applicable retrieval without this separation.",
        "- Missing pinned files may exist in the working tree/newer commits, but they are outside the frozen index; historical Phase 6.2 rows are preserved and not treated as applicable retrieval.",
        "- No dataset, split, frozen index, or Phase 6.2 result was modified.",
    ])
    (out_dir / "DATASET_QUALITY.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out_dir / 'dataset_quality.json'}")
    print(f"wrote {out_dir / 'DATASET_QUALITY.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())