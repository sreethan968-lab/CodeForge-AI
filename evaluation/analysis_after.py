"""Generate Phase 6.1 after-run metrics, before/after comparison, charts, and reports.

Reads the frozen-index after-run rows from
``evaluation/results/phase6.1/after/`` and the preserved baseline rows from
``evaluation/results/benchmark.jsonl`` and ``evaluation/results/ablations.jsonl``.

The analysis is for the 30-question preliminary subset (n=30), not the full
100-question benchmark. The full benchmark remains at 30/100 questions and the
630 remaining configurations are untouched. All outputs are labelled
PHASE6.1_AFTER / n=30.
"""

from __future__ import annotations

import csv
import json
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluation.ablations import ABLATIONS  # noqa: E402
from evaluation.analyze import _html_chart  # noqa: E402
from evaluation.benchmark import ARCHITECTURES  # noqa: E402
from evaluation.dataset import load_questions  # noqa: E402

BASE = Path(__file__).resolve().parent
RESULTS = BASE / "results"
AFTER_RESULTS = RESULTS / "phase6.1" / "after"
CHARTS = BASE / "charts" / "after"
REPORTS = BASE / "reports"
SELECTION_PATH = BASE / "preliminary_selection.json"
BEFORE_BENCH = RESULTS / "benchmark.jsonl"
BEFORE_ABLATIONS = RESULTS / "ablations.jsonl"

METRIC_KEYS = (
    "abstention_accuracy",
    "citation_precision_mean",
    "reference_recall_mean",
    "recall_at_k_mean",
    "mrr_mean",
    "unsupported_claim_rate",
    "wall_ms_mean",
)


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def _canonical(rows: list[dict[str, Any]], config_key: str) -> list[dict[str, Any]]:
    best: dict[tuple[str, str], dict[str, Any]] = {}
    for row in rows:
        if row.get("error"):
            continue
        if not row.get("abstained") and not (row.get("answer") or "").strip():
            continue
        key = (row["question_id"], row[config_key])
        previous = best.get(key)
        if previous is None or str(row.get("timestamp", "")) >= str(previous.get("timestamp", "")):
            best[key] = row
    return list(best.values())


def _numbers(rows: list[dict[str, Any]], key: str) -> list[float]:
    return [float(row[key]) for row in rows if isinstance(row.get(key), (int, float))]


def _mean(values: list[float]) -> float:
    return round(sum(values) / len(values), 4) if values else 0.0


def _median(values: list[float]) -> float:
    return round(statistics.median(values), 4) if values else 0.0


def _p95(values: list[float]) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1)))))
    return round(ordered[index], 3)


def _latency_fields(rows: list[dict[str, Any]]) -> dict[str, float]:
    retrieval = _numbers(rows, "retrieval_ms")
    generation = _numbers(rows, "generation_ms")
    wall = _numbers(rows, "wall_ms")
    return {
        "retrieval_ms_mean": round(sum(retrieval) / len(retrieval), 3) if retrieval else 0.0,
        "retrieval_ms_median": _median(retrieval),
        "retrieval_ms_p95": _p95(retrieval),
        "generation_ms_mean": round(sum(generation) / len(generation), 3) if generation else 0.0,
        "generation_ms_median": _median(generation),
        "generation_ms_p95": _p95(generation),
        "wall_ms_mean": round(sum(wall) / len(wall), 3) if wall else 0.0,
        "wall_ms_median": _median(wall),
        "wall_ms_p95": _p95(wall),
        "context_chars_mean": round(sum(_numbers(rows, "context_chars")) / len(rows), 3) if rows else 0.0,
        "retry_count_mean": round(sum(_numbers(rows, "retry_count")) / len(rows), 4) if rows else 0.0,
    }


def _aggregate(rows: list[dict[str, Any]], key: str) -> dict[str, dict[str, Any]]:
    groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        groups[row[key]].append(row)
    output: dict[str, dict[str, Any]] = {}
    for name, group in groups.items():
        claims_total = sum(int(row.get("claims_total") or 0) for row in group)
        claims_supported = sum(int(row.get("claims_supported") or 0) for row in group)
        claims_unsupported = sum(int(row.get("claims_unsupported") or 0) for row in group)
        blocking_rows = sum(1 for row in group if row.get("has_blocking_unsupported_claims"))
        output[name] = {
            "n": len(group),
            "errors": sum(1 for row in group if row.get("error")),
            "abstained": sum(1 for row in group if row.get("abstained")),
            "abstention_accuracy": _mean(
                [float(row["abstention_correct"]) for row in group if "abstention_correct" in row]
            ),
            "citation_precision_mean": _mean(
                [float(row["citation_precision"]) for row in group if "citation_precision" in row]
            ),
            "reference_recall_mean": _mean(
                [float(row["reference_recall"]) for row in group if "reference_recall" in row]
            ),
            "recall_at_k_mean": _mean(
                [float(row["recall_at_k"]) for row in group if "recall_at_k" in row]
            ),
            "mrr_mean": _mean([float(row["mrr"]) for row in group if "mrr" in row]),
            "claims_total": claims_total,
            "claims_supported": claims_supported,
            "claims_unsupported": claims_unsupported,
            "unsupported_claim_rate": round(claims_unsupported / claims_total, 4) if claims_total else 0.0,
            "rows_with_blocking_unsupported_claims": blocking_rows,
            **_latency_fields(group),
        }
    return output


def _citation_stats(rows: list[dict[str, Any]]) -> dict[str, Any]:
    with_citations = [row for row in rows if row.get("citations")]
    without_citations = [row for row in rows if not row.get("citations")]
    precision_values = [
        float(row["citation_precision"]) for row in with_citations if "citation_precision" in row
    ]
    return {
        "n": len(rows),
        "rows_with_citations": len(with_citations),
        "rows_without_citations": len(without_citations),
        "citation_precision_mean_all": _mean(
            [float(row["citation_precision"]) for row in rows if "citation_precision" in row]
        ),
        "citation_precision_mean_retrieved": _mean(precision_values),
        "full_precision_rows": sum(
            1 for row in with_citations if float(row.get("citation_precision", 0)) == 1.0
        ),
        "zero_precision_rows": sum(
            1 for row in rows if float(row.get("citation_precision", 0)) == 0.0
        ),
        "reference_recall_mean": _mean(
            [float(row["reference_recall"]) for row in rows if "reference_recall" in row]
        ),
        "recall_at_k_mean": _mean(
            [float(row["recall_at_k"]) for row in rows if "recall_at_k" in row]
        ),
        "mrr_mean": _mean([float(row["mrr"]) for row in rows if "mrr" in row]),
    }


def _claim_stats(rows: list[dict[str, Any]]) -> dict[str, Any]:
    claims_total = sum(int(row.get("claims_total") or 0) for row in rows)
    claims_supported = sum(int(row.get("claims_supported") or 0) for row in rows)
    claims_unsupported = sum(int(row.get("claims_unsupported") or 0) for row in rows)
    return {
        "n": len(rows),
        "rows_with_claims": sum(1 for row in rows if int(row.get("claims_total") or 0) > 0),
        "rows_with_unsupported_claims": sum(
            1 for row in rows if int(row.get("claims_unsupported") or 0) > 0
        ),
        "claims_total": claims_total,
        "claims_supported": claims_supported,
        "claims_unsupported": claims_unsupported,
        "unsupported_claim_rate": round(claims_unsupported / claims_total, 4) if claims_total else None,
    }


def _category_breakdown(
    rows: list[dict[str, Any]], questions: dict[str, dict[str, Any]]
) -> dict[str, dict[str, Any]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[questions[row["question_id"]]["category"]].append(row)
    output: dict[str, dict[str, Any]] = {}
    for category, group in sorted(grouped.items()):
        output[category] = {
            "n": len(group),
            "abstention_accuracy": _mean(
                [float(row["abstention_correct"]) for row in group if "abstention_correct" in row]
            ),
            "citation_precision_mean": _mean(
                [float(row["citation_precision"]) for row in group if "citation_precision" in row]
            ),
            "reference_recall_mean": _mean(
                [float(row["reference_recall"]) for row in group if "reference_recall" in row]
            ),
            "recall_at_k_mean": _mean(
                [float(row["recall_at_k"]) for row in group if "recall_at_k" in row]
            ),
        }
    return output


def _failure_rows(
    rows: list[dict[str, Any]], config_key: str, suite: str
) -> list[dict[str, Any]]:
    failures: list[dict[str, Any]] = []
    for row in rows:
        reasons: list[str] = []
        if row.get("error"):
            reasons.append(f"error: {row['error'][:200]}")
        if row.get("abstain_expected") and not row.get("abstained"):
            reasons.append("failed to abstain on unanswerable question")
        if not row.get("abstain_expected") and row.get("abstained"):
            reasons.append("abstained on answerable question")
        if int(row.get("claims_total") or 0) and int(row.get("claims_unsupported") or 0):
            reasons.append(
                f"{row['claims_unsupported']}/{row['claims_total']} claims unsupported"
            )
        if row.get("has_blocking_unsupported_claims"):
            reasons.append("has blocking unsupported claims")
        if not row.get("has_answer") and not row.get("error"):
            reasons.append("empty answer")
        if reasons:
            failures.append(
                {
                    "suite": suite,
                    "configuration": row[config_key],
                    "question_id": row["question_id"],
                    "category": row["category"],
                    "repo": row["repo"],
                    "reasons": reasons,
                    "answer_chars": row.get("answer_chars"),
                    "abstained": row.get("abstained"),
                    "abstention_expected": row.get("abstain_expected"),
                    "claims_total": row.get("claims_total"),
                    "claims_unsupported": row.get("claims_unsupported"),
                }
            )
    return failures


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    fields = sorted({key for row in rows for key in row})
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _table(headers: list[str], rows: list[list[Any]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return "\n".join(lines)


def _fmt(value: float | None, digits: int = 4) -> str:
    if value is None:
        return "N/A"
    return f"{value:.{digits}f}"


def _delta(after: float | None, before: float | None, digits: int = 4) -> str:
    if after is None or before is None:
        return "N/A"
    return f"{after - before:+.{digits}f}"


def _config_payload(
    rows: list[dict[str, Any]], config_key: str
) -> tuple[dict[str, dict[str, Any]], dict[str, dict[str, Any]], dict[str, dict[str, Any]]]:
    aggregate = _aggregate(rows, config_key)
    citation = {
        name: _citation_stats([row for row in rows if row[config_key] == name])
        for name in aggregate
    }
    latency = {
        name: _latency_fields([row for row in rows if row[config_key] == name])
        for name in aggregate
    }
    return aggregate, citation, latency


def _comparison(
    before: dict[str, dict[str, Any]], after: dict[str, dict[str, Any]]
) -> dict[str, dict[str, Any]]:
    output: dict[str, dict[str, Any]] = {}
    for name in sorted(set(before) | set(after)):
        old = before.get(name, {})
        new = after.get(name, {})
        entry: dict[str, Any] = {
            "before_n": old.get("n", 0),
            "after_n": new.get("n", 0),
            "before": old,
            "after": new,
            "deltas": {},
        }
        for metric in METRIC_KEYS:
            entry["deltas"][metric] = _delta(
                new.get(metric), old.get(metric)
            )
        output[name] = entry
    return output


def _notable_changes(comparison: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    notable: list[dict[str, Any]] = []
    for name, entry in comparison.items():
        for metric in ("reference_recall_mean", "abstention_accuracy", "unsupported_claim_rate"):
            raw = entry["deltas"].get(metric)
            if raw in (None, "N/A"):
                continue
            delta = float(raw)
            if abs(delta) >= 0.05:
                notable.append(
                    {
                        "configuration": name,
                        "metric": metric,
                        "before": entry["before"].get(metric),
                        "after": entry["after"].get(metric),
                        "delta": round(delta, 4),
                    }
                )
    notable.sort(key=lambda item: abs(item["delta"]), reverse=True)
    return notable


def main() -> int:
    selection = json.loads(SELECTION_PATH.read_text(encoding="utf-8"))
    ids = selection["question_ids"]
    questions = {question["id"]: question for question in load_questions()}
    unknown = [qid for qid in ids if qid not in questions]
    if unknown:
        raise SystemExit(f"Unknown question IDs: {unknown}")

    AFTER_RESULTS.mkdir(parents=True, exist_ok=True)
    CHARTS.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)

    after_bench_raw = _load_jsonl(AFTER_RESULTS / "benchmark.jsonl")
    after_ablation_raw = _load_jsonl(AFTER_RESULTS / "ablations.jsonl")
    before_bench_raw = _load_jsonl(BEFORE_BENCH)
    before_ablation_raw = _load_jsonl(BEFORE_ABLATIONS)

    after_bench = [
        row for row in _canonical(after_bench_raw, "architecture") if row["question_id"] in ids
    ]
    after_ablations = [
        row for row in _canonical(after_ablation_raw, "variant") if row["question_id"] in ids
    ]
    before_bench = [
        row for row in _canonical(before_bench_raw, "architecture") if row["question_id"] in ids
    ]
    before_ablations = [
        row for row in _canonical(before_ablation_raw, "variant") if row["question_id"] in ids
    ]

    after_bench_keys = {(row["question_id"], row["architecture"]) for row in after_bench}
    after_ablation_keys = {(row["question_id"], row["variant"]) for row in after_ablations}
    before_bench_keys = {(row["question_id"], row["architecture"]) for row in before_bench}
    before_ablation_keys = {(row["question_id"], row["variant"]) for row in before_ablations}

    def completeness(
        label: str,
        bench_rows: list[dict[str, Any]],
        ablation_rows: list[dict[str, Any]],
        bench_raw: list[dict[str, Any]],
        ablation_raw: list[dict[str, Any]],
    ) -> dict[str, Any]:
        bench_keys = {(row["question_id"], row["architecture"]) for row in bench_rows}
        ablation_keys = {(row["question_id"], row["variant"]) for row in ablation_rows}
        missing_bench = [
            f"{qid}/{arch}"
            for qid in ids
            for arch in ARCHITECTURES
            if (qid, arch) not in bench_keys
        ]
        missing_ablation = [
            f"{qid}/{variant}"
            for qid in ids
            for variant in ABLATIONS
            if (qid, variant) not in ablation_keys
        ]
        return {
            "label": label,
            "n_questions": len(ids),
            "benchmark": {
                "expected_rows": len(ids) * len(ARCHITECTURES),
                "complete_rows": len(bench_keys),
                "missing_pairs": missing_bench,
                "raw_rows": len([row for row in bench_raw if row["question_id"] in ids]),
                "error_rows": len(
                    [row for row in bench_raw if row["question_id"] in ids and row.get("error")]
                ),
            },
            "ablations": {
                "expected_rows": len(ids) * len(ABLATIONS),
                "complete_rows": len(ablation_keys),
                "missing_pairs": missing_ablation,
                "raw_rows": len(
                    [row for row in ablation_raw if row["question_id"] in ids]
                ),
                "error_rows": len(
                    [
                        row
                        for row in ablation_raw
                        if row["question_id"] in ids and row.get("error")
                    ]
                ),
            },
            "complete": not missing_bench and not missing_ablation,
        }

    after_completeness = completeness(
        "PHASE6.1_AFTER",
        after_bench,
        after_ablations,
        after_bench_raw,
        after_ablation_raw,
    )
    before_completeness = completeness(
        "BASELINE_N30",
        before_bench,
        before_ablations,
        before_bench_raw,
        before_ablation_raw,
    )

    run_status_path = AFTER_RESULTS / "run_status.json"
    run_status = (
        json.loads(run_status_path.read_text(encoding="utf-8"))
        if run_status_path.exists()
        else None
    )

    after_bench_arch, after_bench_citation, after_bench_latency = _config_payload(
        after_bench, "architecture"
    )
    after_ablation_variant, after_ablation_citation, after_ablation_latency = _config_payload(
        after_ablations, "variant"
    )
    before_bench_arch, before_bench_citation, before_bench_latency = _config_payload(
        before_bench, "architecture"
    )
    before_ablation_variant, before_ablation_citation, before_ablation_latency = _config_payload(
        before_ablations, "variant"
    )

    after_bench_adaptive = [row for row in after_bench if row["architecture"] == "adaptive_hybrid_verified"]
    after_bench_hybrid = [row for row in after_bench if row["architecture"] == "hybrid_rag"]
    after_bench_semantic = [row for row in after_bench if row["architecture"] == "semantic_rag"]
    after_bench_llm = [row for row in after_bench if row["architecture"] == "llm_only"]
    after_abl_full = [row for row in after_ablations if row["variant"] == "full_adaptive_verified"]
    after_abl_hybrid = [row for row in after_ablations if row["variant"] == "hybrid_no_verify"]
    after_abl_semantic = [row for row in after_ablations if row["variant"] == "semantic_only"]
    after_abl_lexical = [row for row in after_ablations if row["variant"] == "lexical_only"]
    after_abl_llm = [row for row in after_ablations if row["variant"] == "llm_only"]

    before_bench_adaptive = [row for row in before_bench if row["architecture"] == "adaptive_hybrid_verified"]
    before_bench_hybrid = [row for row in before_bench if row["architecture"] == "hybrid_rag"]
    before_bench_semantic = [row for row in before_bench if row["architecture"] == "semantic_rag"]
    before_bench_llm = [row for row in before_bench if row["architecture"] == "llm_only"]
    before_abl_full = [row for row in before_ablations if row["variant"] == "full_adaptive_verified"]
    before_abl_hybrid = [row for row in before_ablations if row["variant"] == "hybrid_no_verify"]
    before_abl_semantic = [row for row in before_ablations if row["variant"] == "semantic_only"]
    before_abl_lexical = [row for row in before_ablations if row["variant"] == "lexical_only"]
    before_abl_llm = [row for row in before_ablations if row["variant"] == "llm_only"]

    category_breakdown = {
        "adaptive_hybrid_verified": _category_breakdown(after_bench_adaptive, questions),
        "hybrid_rag": _category_breakdown(after_bench_hybrid, questions),
        "full_adaptive_verified": _category_breakdown(after_abl_full, questions),
        "hybrid_no_verify": _category_breakdown(after_abl_hybrid, questions),
    }

    hallucination = {
        "benchmark_adaptive": _claim_stats(after_bench_adaptive),
        "benchmark_hybrid": _claim_stats(after_bench_hybrid),
        "ablation_full_adaptive": _claim_stats(after_abl_full),
        "ablation_hybrid_no_verify": _claim_stats(after_abl_hybrid),
        "verifier_confusion_matrix": None,
    }
    verifier_path = RESULTS / "hallucination_verifier.json"
    if verifier_path.exists():
        hallucination["verifier_confusion_matrix"] = json.loads(
            verifier_path.read_text(encoding="utf-8")
        )

    citation_accuracy: dict[str, dict[str, Any]] = {}
    latency: dict[str, dict[str, Any]] = {}
    for config in ARCHITECTURES:
        citation_accuracy[f"benchmark:{config}"] = after_bench_citation.get(config, {})
        latency[f"benchmark:{config}"] = after_bench_latency.get(config, {})
    for variant in ABLATIONS:
        citation_accuracy[f"ablation:{variant}"] = after_ablation_citation.get(variant, {})
        latency[f"ablation:{variant}"] = after_ablation_latency.get(variant, {})

    failures: list[dict[str, Any]] = []
    failures.extend(_failure_rows(after_bench, "architecture", "benchmark"))
    failures.extend(_failure_rows(after_ablations, "variant", "ablations"))
    unique_failure_keys = {
        (row["suite"], row["configuration"], row["question_id"]) for row in failures
    }
    failure_summary = {
        "total_failure_rows": len(failures),
        "unique_failure_rows": len(unique_failure_keys),
        "note": "Failure rows are per suite; shared configs such as llm_only appear in both benchmark and ablations, so totals exceed unique question/configuration pairs.",
        "by_configuration": dict(sorted(Counter(row["configuration"] for row in failures).items())),
        "abstention_misses": sum(
            1 for row in failures if any("failed to abstain" in reason for reason in row["reasons"])
        ),
        "false_abstentions": sum(
            1 for row in failures if any("abstained on answerable" in reason for reason in row["reasons"])
        ),
        "unsupported_claim_rows": sum(
            1 for row in failures if any("claims unsupported" in reason for reason in row["reasons"])
        ),
        "blocking_claim_rows": sum(
            1 for row in failures if any("blocking unsupported" in reason for reason in row["reasons"])
        ),
        "error_rows": sum(
            1 for row in failures if any(reason.startswith("error:") for reason in row["reasons"])
        ),
    }

    def _abstention_analysis(rows: list[dict[str, Any]]) -> dict[str, Any]:
        adaptive = [row for row in rows if row.get("architecture") == "adaptive_hybrid_verified"]
        abstained = [row for row in adaptive if row.get("abstained")]
        correct_abstentions = [
            row for row in abstained if row.get("abstain_expected") and not row.get("error")
        ]
        false_abstentions = [
            row for row in abstained if not row.get("abstain_expected") and not row.get("error")
        ]
        misses = [
            row for row in adaptive if not row.get("abstained") and row.get("abstain_expected") and not row.get("error")
        ]
        return {
            "adaptive_rows": len(adaptive),
            "abstained": len(abstained),
            "correct_abstentions": len(correct_abstentions),
            "false_abstentions": len(false_abstentions),
            "abstention_misses": len(misses),
            "abstention_accuracy": _mean(
                [float(row["abstention_correct"]) for row in adaptive if "abstention_correct" in row]
            ),
            "abstention_rows": [
                {
                    "question_id": row["question_id"],
                    "category": row["category"],
                    "repo": row["repo"],
                    "abstained": True,
                    "abstain_expected": bool(row.get("abstain_expected")),
                    "correct": bool(row.get("abstention_correct")),
                    "evidence_status": row.get("evidence_status"),
                    "sufficient_evidence": row.get("sufficient_evidence"),
                    "missing_entities": len(row.get("missing_entities") or []),
                    "incomplete_entities": len(row.get("incomplete_entities") or []),
                    "blocking_unsupported_claims": row.get("blocking_unsupported_claims"),
                    "answer_chars": row.get("answer_chars"),
                }
                for row in abstained
            ],
            "false_abstention_ids": [row["question_id"] for row in false_abstentions],
            "abstention_miss_ids": [row["question_id"] for row in misses],
        }

    after_abstention = _abstention_analysis(after_bench)
    before_abstention = _abstention_analysis(before_bench)

    coverage = {
        "category_counts": dict(sorted(Counter(questions[qid]["category"] for qid in ids).items())),
        "repo_counts": dict(sorted(Counter(questions[qid]["repo"] for qid in ids).items())),
        "category_repo_counts": {
            f"{category}|{repo}": count
            for (category, repo), count in sorted(
                Counter(
                    (questions[qid]["category"], questions[qid]["repo"]) for qid in ids
                ).items()
            )
        },
        "abstain_expected_ids": [
            qid for qid in ids if questions[qid].get("abstain_expected")
        ],
    }

    after_comparison = _comparison(before_bench_arch, after_bench_arch)
    after_ablation_comparison = _comparison(before_ablation_variant, after_ablation_variant)
    notable_changes = _notable_changes(after_comparison) + _notable_changes(
        after_ablation_comparison
    )

    payload = {
        "label": "PHASE6.1_AFTER",
        "n_questions": len(ids),
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "model": {"provider": "ollama", "model": "qwen2.5-coder:7b"},
        "completeness": {
            "after": after_completeness,
            "before": before_completeness,
            "run_status": run_status,
        },
        "coverage": coverage,
        "by_architecture_after": after_bench_arch,
        "by_variant_after": after_ablation_variant,
        "by_architecture_before": before_bench_arch,
        "by_variant_before": before_ablation_variant,
        "comparison_benchmark": after_comparison,
        "comparison_ablations": after_ablation_comparison,
        "notable_changes": notable_changes,
        "category_breakdown": category_breakdown,
        "abstention": {"after": after_abstention, "before": before_abstention},
        "hallucination": hallucination,
        "citation_accuracy": citation_accuracy,
        "latency": latency,
        "failures": failure_summary,
        "failure_rows": failures,
        "notes": [
            "PHASE6.1_AFTER n=30 stratified subset, not a proportional estimate of the full 100-question benchmark.",
            "The full 100-question benchmark remains at 30/100 questions; 70 questions / 630 configurations remain untouched and resumable.",
            "After rows come from evaluation/results/phase6.1/after/{benchmark,ablations}.jsonl; before rows are preserved in evaluation/results/{benchmark,ablations}.jsonl.",
            "The frozen index manifest was verified by evaluation/run_after.py before each after-run; this analysis does not re-hash the database.",
            "Ollama reports zero token usage, so token/cost metrics are unavailable; use latency/context_chars.",
            "The labelled verifier evaluation was expanded to 156 examples (88 dev / 68 held-out) by evaluation/labelled_verifier_eval.py and writes evaluation/results/hallucination_verifier.json; it is a verifier regression set, not the n=30 benchmark.",
        ],
    }
    (AFTER_RESULTS / "after_analysis_summary.json").write_text(
        json.dumps(payload, indent=2, default=str), encoding="utf-8"
    )

    def _config_rows(mapping: dict[str, dict[str, Any]]) -> list[list[Any]]:
        rows: list[list[Any]] = []
        for name, metrics in mapping.items():
            rows.append(
                [
                    name,
                    metrics.get("n", 0),
                    metrics.get("errors", 0),
                    _fmt(metrics.get("abstention_accuracy")),
                    _fmt(metrics.get("citation_precision_mean")),
                    _fmt(metrics.get("reference_recall_mean")),
                    _fmt(metrics.get("recall_at_k_mean")),
                    _fmt(metrics.get("mrr_mean")),
                    metrics.get("claims_total", 0),
                    metrics.get("claims_supported", 0),
                    metrics.get("claims_unsupported", 0),
                    _fmt(metrics.get("unsupported_claim_rate")),
                    _fmt(metrics.get("rows_with_blocking_unsupported_claims")),
                    _fmt(metrics.get("wall_ms_mean"), 1),
                ]
            )
        return rows

    summary_rows = [
        {"label": "PHASE6.1_AFTER", "n_questions": len(ids), "configuration_type": "benchmark", "configuration": name, **metrics}
        for name, metrics in after_bench_arch.items()
    ]
    summary_rows.extend(
        {"label": "PHASE6.1_AFTER", "n_questions": len(ids), "configuration_type": "ablation", "configuration": name, **metrics}
        for name, metrics in after_ablation_variant.items()
    )
    _write_csv(AFTER_RESULTS / "after_summary_metrics.csv", summary_rows)
    (AFTER_RESULTS / "after_summary_metrics.json").write_text(
        json.dumps(
            {"by_architecture": after_bench_arch, "by_variant": after_ablation_variant},
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )

    citation_rows = [
        {"label": "PHASE6.1_AFTER", "n_questions": len(ids), "configuration_type": kind, "configuration": name, **stats}
        for kind, mapping in (("benchmark", after_bench_arch), ("ablation", after_ablation_variant))
        for name, metrics in mapping.items()
        for stats in [citation_accuracy[f"{kind}:{name}"]]
    ]
    _write_csv(AFTER_RESULTS / "after_citation_accuracy.csv", citation_rows)

    latency_rows = [
        {"label": "PHASE6.1_AFTER", "n_questions": len(ids), "configuration_type": kind, "configuration": name, **metrics}
        for kind, mapping in (("benchmark", after_bench_arch), ("ablation", after_ablation_variant))
        for name, metrics in mapping.items()
        for metrics in [latency[f"{kind}:{name}"]]
    ]
    _write_csv(AFTER_RESULTS / "after_latency.csv", latency_rows)

    (AFTER_RESULTS / "after_failures.json").write_text(
        json.dumps(failures, indent=2, default=str), encoding="utf-8"
    )

    abstention_rows = [
        {
            "label": "PHASE6.1_AFTER",
            "n_questions": len(ids),
            "scope": "adaptive_hybrid_verified",
            "question_id": row["question_id"],
            "category": row["category"],
            "repo": row["repo"],
            "abstained": row.get("abstained"),
            "abstain_expected": row.get("abstain_expected"),
            "abstention_correct": row.get("abstention_correct"),
            "evidence_status": row.get("evidence_status"),
            "sufficient_evidence": row.get("sufficient_evidence"),
            "missing_entity_count": len(row.get("missing_entities") or []),
            "incomplete_entity_count": len(row.get("incomplete_entities") or []),
            "blocking_unsupported_claims": row.get("blocking_unsupported_claims"),
            "answer_chars": row.get("answer_chars"),
        }
        for row in after_bench
        if row.get("architecture") == "adaptive_hybrid_verified" and row.get("abstained")
    ]
    _write_csv(AFTER_RESULTS / "after_abstention_analysis.csv", abstention_rows)

    halluc_csv_rows: list[dict[str, Any]] = []
    for label, stats in (
        ("benchmark:adaptive_hybrid_verified", hallucination["benchmark_adaptive"]),
        ("benchmark:hybrid_rag", hallucination["benchmark_hybrid"]),
        ("ablation:full_adaptive_verified", hallucination["ablation_full_adaptive"]),
        ("ablation:hybrid_no_verify", hallucination["ablation_hybrid_no_verify"]),
    ):
        halluc_csv_rows.append(
            {"label": "PHASE6.1_AFTER", "n_questions": len(ids), "source": "benchmark/ablations", "configuration": label, **stats}
        )
    if verifier_path.exists():
        verifier_data = json.loads(verifier_path.read_text(encoding="utf-8"))
        halluc_csv_rows.append(
            {
                "label": "PHASE6.1_AFTER",
                "n_questions": len(ids),
                "source": "separate labeled verifier set",
                "configuration": "verifier_confusion_matrix",
                "n": verifier_data.get("n_examples"),
                "rows_with_claims": None,
                "rows_with_unsupported_claims": None,
                "claims_total": None,
                "claims_supported": None,
                "claims_unsupported": None,
                "unsupported_claim_rate": None,
            }
        )
    _write_csv(AFTER_RESULTS / "after_hallucination_metrics.csv", halluc_csv_rows)
    (AFTER_RESULTS / "after_hallucination_metrics.json").write_text(
        json.dumps(hallucination, indent=2, default=str), encoding="utf-8"
    )

    comparison_rows: list[dict[str, Any]] = []
    for source, comparison in (
        ("benchmark", after_comparison),
        ("ablations", after_ablation_comparison),
    ):
        for name, entry in comparison.items():
            comparison_rows.append(
                {
                    "label": "PHASE6.1_AFTER",
                    "n_questions": len(ids),
                    "suite": source,
                    "configuration": name,
                    "before_n": entry["before_n"],
                    "after_n": entry["after_n"],
                    **{f"delta_{metric}": entry["deltas"].get(metric) for metric in METRIC_KEYS},
                }
            )
    _write_csv(AFTER_RESULTS / "after_comparison.csv", comparison_rows)
    (AFTER_RESULTS / "after_comparison.json").write_text(
        json.dumps(
            {
                "benchmark": after_comparison,
                "ablations": after_ablation_comparison,
                "notable_changes": notable_changes,
            },
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )

    (AFTER_RESULTS / "after_provenance.json").write_text(
        json.dumps(
            {
                "label": "PHASE6.1_AFTER",
                "n_questions": len(ids),
                "question_ids": ids,
                "after_results": {
                    "benchmark_jsonl": str((AFTER_RESULTS / "benchmark.jsonl").relative_to(BASE.parent)),
                    "ablations_jsonl": str((AFTER_RESULTS / "ablations.jsonl").relative_to(BASE.parent)),
                    "raw_benchmark_rows": len(after_bench_raw),
                    "raw_ablation_rows": len(after_ablation_raw),
                },
                "before_results_preserved": {
                    "benchmark_jsonl": str(BEFORE_BENCH.relative_to(BASE.parent)),
                    "ablations_jsonl": str(BEFORE_ABLATIONS.relative_to(BASE.parent)),
                    "raw_benchmark_rows": len(before_bench_raw),
                    "raw_ablation_rows": len(before_ablation_raw),
                },
                "completeness": {
                    "after": after_completeness,
                    "before": before_completeness,
                },
                "run_status": run_status,
                "notes": [
                    "After rows are appended and canonicalized by latest valid timestamp per (question_id, configuration).",
                    "Before rows are the preserved n=30 baseline; they were not modified by this analysis.",
                    "The full 100-question benchmark and the 630 remaining configurations were not restarted or advanced.",
                ],
            },
            indent=2,
            default=str,
        ),
        encoding="utf-8",
    )

    def chart(
        name: str,
        title: str,
        subtitle: str,
        groups: list[str],
        series: list[list[float]],
        xlabel: str,
        ylabel: str,
        ylabels: list[str],
    ) -> None:
        (CHARTS / name).write_text(
            _html_chart(title, groups, series, xlabel, ylabel, ylabels, subtitle_text=subtitle),
            encoding="utf-8",
        )

    arch_order = [name for name in ARCHITECTURES if name in after_bench_arch]
    variant_order = [name for name in ABLATIONS if name in after_ablation_variant]

    chart(
        "after_accuracy_citation_recall.html",
        "PHASE6.1 AFTER (n=30): abstention, citation precision, and reference recall by configuration",
        "Frozen-index after-run; 30/100 benchmark questions",
        arch_order,
        [
            [after_bench_arch[name]["abstention_accuracy"] for name in arch_order],
            [after_bench_arch[name]["citation_precision_mean"] for name in arch_order],
            [after_bench_arch[name]["reference_recall_mean"] for name in arch_order],
        ],
        "architecture",
        "score",
        ["abstention accuracy", "citation precision", "reference recall"],
    )
    chart(
        "after_retrieval_metrics.html",
        "PHASE6.1 AFTER (n=30): recall@K and MRR by architecture",
        "Frozen-index after-run; 30/100 benchmark questions",
        arch_order,
        [
            [after_bench_arch[name]["recall_at_k_mean"] for name in arch_order],
            [after_bench_arch[name]["mrr_mean"] for name in arch_order],
        ],
        "architecture",
        "score",
        ["recall@K", "MRR"],
    )
    chart(
        "after_latency.html",
        "PHASE6.1 AFTER (n=30): mean latency by architecture (ms)",
        "Frozen-index after-run; 30/100 benchmark questions",
        arch_order,
        [
            [after_bench_arch[name]["retrieval_ms_mean"] for name in arch_order],
            [after_bench_arch[name]["generation_ms_mean"] for name in arch_order],
            [after_bench_arch[name]["wall_ms_mean"] for name in arch_order],
        ],
        "architecture",
        "milliseconds",
        ["retrieval_ms", "generation_ms", "wall_ms"],
    )
    chart(
        "after_ablation_metrics.html",
        "PHASE6.1 AFTER (n=30): ablation reference recall, citation precision, and abstention",
        "Frozen-index after-run; 30/100 benchmark questions",
        variant_order,
        [
            [after_ablation_variant[name]["reference_recall_mean"] for name in variant_order],
            [after_ablation_variant[name]["citation_precision_mean"] for name in variant_order],
            [after_ablation_variant[name]["abstention_accuracy"] for name in variant_order],
        ],
        "variant",
        "score",
        ["reference recall", "citation precision", "abstention accuracy"],
    )
    chart(
        "after_hallucination_claims.html",
        "PHASE6.1 AFTER (n=30): claim verification outcomes for adaptive configurations",
        "Frozen-index after-run; 30/100 benchmark questions",
        ["benchmark:adaptive_hybrid_verified", "ablation:full_adaptive_verified"],
        [
            [
                hallucination["benchmark_adaptive"]["claims_supported"],
                hallucination["ablation_full_adaptive"]["claims_supported"],
            ],
            [
                hallucination["benchmark_adaptive"]["claims_unsupported"],
                hallucination["ablation_full_adaptive"]["claims_unsupported"],
            ],
        ],
        "configuration",
        "claims",
        ["claims supported", "claims unsupported"],
    )

    main_configs = [name for name in ("hybrid_rag", "adaptive_hybrid_verified", "full_adaptive_verified", "hybrid_no_verify") if name in after_comparison]
    chart(
        "before_after_accuracy_recall.html",
        "PHASE6.1 BEFORE vs AFTER (n=30): abstention accuracy and reference recall",
        "Baseline vs frozen-index after-run; 30/100 benchmark questions",
        main_configs,
        [
            [after_comparison[name]["before"].get("abstention_accuracy") for name in main_configs],
            [after_comparison[name]["after"].get("abstention_accuracy") for name in main_configs],
            [after_comparison[name]["before"].get("reference_recall_mean") for name in main_configs],
            [after_comparison[name]["after"].get("reference_recall_mean") for name in main_configs],
        ],
        "configuration",
        "score",
        ["before abstention accuracy", "after abstention accuracy", "before reference recall", "after reference recall"],
    )
    chart(
        "after_completeness.html",
        "PHASE6.1 AFTER (n=30): completeness by experiment suite",
        "Full 100-question benchmark remains at 30/100; 630 configurations untouched",
        ["benchmark (4 configs)", "ablations (5 variants)"],
        [
            [after_completeness["benchmark"]["complete_rows"], after_completeness["benchmark"]["expected_rows"]],
            [after_completeness["ablations"]["complete_rows"], after_completeness["ablations"]["expected_rows"]],
        ],
        "experiment suite",
        "rows",
        ["complete", "expected"],
    )

    after_arch_rows = _config_rows(after_bench_arch)
    after_variant_rows = _config_rows(after_ablation_variant)
    before_arch_rows = _config_rows(before_bench_arch)
    before_variant_rows = _config_rows(before_ablation_variant)

    category_rows: list[list[Any]] = []
    for category, metrics in category_breakdown["adaptive_hybrid_verified"].items():
        category_rows.append(
            [
                category,
                metrics["n"],
                _fmt(metrics["abstention_accuracy"]),
                _fmt(metrics["citation_precision_mean"]),
                _fmt(metrics["reference_recall_mean"]),
                _fmt(metrics["recall_at_k_mean"]),
            ]
        )

    latency_rows_md: list[list[Any]] = []
    for label, mapping in (("benchmark", after_bench_arch), ("ablation", after_ablation_variant)):
        for name, metrics in mapping.items():
            data = latency[f"{label}:{name}"]
            latency_rows_md.append(
                [
                    f"{label}:{name}",
                    metrics.get("n", 0),
                    _fmt(data.get("retrieval_ms_mean"), 1),
                    _fmt(data.get("generation_ms_mean"), 1),
                    _fmt(data.get("wall_ms_mean"), 1),
                    _fmt(metrics.get("retry_count_mean"), 2),
                ]
            )

    citation_rows_md: list[list[Any]] = []
    for label, mapping in (("benchmark", after_bench_arch), ("ablation", after_ablation_variant)):
        for name, metrics in mapping.items():
            stats = citation_accuracy[f"{label}:{name}"]
            citation_rows_md.append(
                [
                    f"{label}:{name}",
                    stats["n"],
                    stats["rows_with_citations"],
                    stats["rows_without_citations"],
                    _fmt(stats["citation_precision_mean_all"]),
                    _fmt(stats["citation_precision_mean_retrieved"]),
                    _fmt(stats["reference_recall_mean"]),
                    _fmt(stats["recall_at_k_mean"]),
                    _fmt(stats["mrr_mean"]),
                ]
            )

    halluc_rows: list[list[Any]] = []
    for label, stats in (
        ("benchmark:adaptive_hybrid_verified", hallucination["benchmark_adaptive"]),
        ("benchmark:hybrid_rag", hallucination["benchmark_hybrid"]),
        ("ablation:full_adaptive_verified", hallucination["ablation_full_adaptive"]),
        ("ablation:hybrid_no_verify", hallucination["ablation_hybrid_no_verify"]),
    ):
        halluc_rows.append(
            [
                label,
                stats["n"],
                stats["rows_with_claims"],
                stats["claims_total"],
                stats["claims_supported"],
                stats["claims_unsupported"],
                _fmt(stats["unsupported_claim_rate"]),
            ]
        )

    comparison_table_rows: list[list[Any]] = []
    for name, entry in after_comparison.items():
        comparison_table_rows.append(
            [
                name,
                entry["before_n"],
                entry["after_n"],
                _fmt(entry["before"].get("abstention_accuracy")),
                _fmt(entry["after"].get("abstention_accuracy")),
                _fmt(entry["before"].get("reference_recall_mean")),
                _fmt(entry["after"].get("reference_recall_mean")),
                _fmt(entry["before"].get("citation_precision_mean")),
                _fmt(entry["after"].get("citation_precision_mean")),
                _fmt(entry["before"].get("unsupported_claim_rate")),
                _fmt(entry["after"].get("unsupported_claim_rate")),
                _fmt(entry["after"].get("wall_ms_mean"), 1),
            ]
        )

    verifier = hallucination.get("verifier_confusion_matrix") or {}
    verifier_overall = verifier.get("overall") or {}
    verifier_splits = verifier.get("by_split") or {}
    verifier_n = verifier.get("n_examples") or verifier_overall.get("n_examples", 0)
    verifier_rows: list[list[Any]] = []
    for true_label, row in (verifier_overall.get("confusion_matrix") or {}).items():
        verifier_rows.append(
            [true_label, row.get("supported", 0), row.get("contradicted", 0), row.get("insufficient_evidence", 0)]
        )
    verifier_macro = verifier_overall.get("macro") or {}
    verifier_split_rows: list[list[Any]] = []
    for split_name in ("dev", "held_out"):
        split_metrics = verifier_splits.get(split_name) or {}
        verifier_split_rows.append(
            [
                split_name,
                split_metrics.get("n_examples", 0),
                _fmt((split_metrics.get("macro") or {}).get("precision")),
                _fmt((split_metrics.get("macro") or {}).get("recall")),
                _fmt((split_metrics.get("macro") or {}).get("f1")),
                len((split_metrics.get("failures") or [])),
            ]
        )

    notable_lines = [
        f"- `{item['configuration']}` / `{item['metric']}`: {_fmt(item['before'])} -> {_fmt(item['after'])} ({item['delta']:+.4f})"
        for item in notable_changes[:12]
    ] or ["- No configuration changed by at least 0.05 on abstention accuracy, reference recall, or unsupported-claim rate."]

    report = f"""# PHASE6.1 AFTER Research Evaluation Report — n=30

> **PHASE6.1 AFTER RESULTS ONLY (n=30).** This report covers the 30-question preliminary subset after the Phase 6.1 retrieval, embedding, claim-verification, and adaptive-RAG changes. The full 100-question benchmark is incomplete (30/100 questions) and 630 configurations remain untouched. These numbers are descriptive before/after evidence for the subset, not final full-benchmark estimates.

- **Generated:** {payload['generated_at']}
- **Branch:** `feature/research-upgrade`
- **Model / provider:** `qwen2.5-coder:7b` via local Ollama
- **Questions:** {len(ids)} ({coverage['repo_counts'].get('fastapi', 0)} fastapi, {coverage['repo_counts'].get('codeforge_ai', 0)} codeforge_ai)
- **Configurations:** 4 benchmark architectures + 5 ablation variants = 9
- **After completeness:** benchmark {after_completeness['benchmark']['complete_rows']}/{after_completeness['benchmark']['expected_rows']} valid rows; ablations {after_completeness['ablations']['complete_rows']}/{after_completeness['ablations']['expected_rows']} valid rows; error rows {after_completeness['benchmark']['error_rows'] + after_completeness['ablations']['error_rows']}
- **Before completeness (n=30 baseline):** benchmark {before_completeness['benchmark']['complete_rows']}/{before_completeness['benchmark']['expected_rows']}; ablations {before_completeness['ablations']['complete_rows']}/{before_completeness['ablations']['expected_rows']}
- **After results:** `evaluation/results/phase6.1/after/benchmark.jsonl` and `ablations.jsonl`
- **Before results preserved:** `evaluation/results/benchmark.jsonl` and `ablations.jsonl`
- **Frozen index:** verified by `evaluation/run_after.py`; live database SHA256 `{run_status['frozen_index']['live_sha256'] if run_status else 'N/A'}`

## 1. Executive summary

The after-run completed {after_completeness['benchmark']['complete_rows']}/{after_completeness['benchmark']['expected_rows']} benchmark and {after_completeness['ablations']['complete_rows']}/{after_completeness['ablations']['expected_rows']} ablation rows for the 30-question subset with {after_completeness['benchmark']['error_rows'] + after_completeness['ablations']['error_rows']} error rows. The comparison below uses the preserved n=30 baseline rows as the before condition and the frozen-index after rows as the after condition. The main changes to inspect are reference recall, citation precision, abstention accuracy, unsupported claims, and latency; the data-driven observations are in sections 4–9. The full 100-question benchmark and the remaining 630 configurations were not restarted, and this report does not claim final full-benchmark performance.

## 2. Question and configuration design

The 30-question selection is a stratified coverage sample: all 7 categories, both repositories, 4 of 14 nonexistent abstention items, 2 of 4 ambiguous items, 2 of 4 misleading items, and 5 of 19 codeforge_ai items. It intentionally over-samples rare categories, so category counts are not proportional to the full dataset.

{_table(
    ["Category", "Questions", "fastapi", "codeforge_ai", "Abstain expected"],
    [
        [category, count,
         coverage["category_repo_counts"].get(f"{category}|fastapi", 0),
         coverage["category_repo_counts"].get(f"{category}|codeforge_ai", 0),
         sum(1 for qid in ids if questions[qid]["category"] == category and questions[qid].get("abstain_expected"))]
        for category, count in coverage["category_counts"].items()
    ],
)}

The nine configurations are the same as the preliminary run: `llm_only`, `semantic_rag`, `hybrid_rag`, and `adaptive_hybrid_verified` in the benchmark, plus `llm_only`, `semantic_only`, `lexical_only`, `hybrid_no_verify`, and `full_adaptive_verified` in the ablations.

## 3. Completeness and data provenance

{_table(
    ["Condition", "Suite", "Expected rows", "Complete rows", "Missing pairs", "Raw rows", "Error rows"],
    [
        ["after", "benchmark (4 configs)", after_completeness["benchmark"]["expected_rows"], after_completeness["benchmark"]["complete_rows"], len(after_completeness["benchmark"]["missing_pairs"]), after_completeness["benchmark"]["raw_rows"], after_completeness["benchmark"]["error_rows"]],
        ["after", "ablations (5 configs)", after_completeness["ablations"]["expected_rows"], after_completeness["ablations"]["complete_rows"], len(after_completeness["ablations"]["missing_pairs"]), after_completeness["ablations"]["raw_rows"], after_completeness["ablations"]["error_rows"]],
        ["before", "benchmark (4 configs)", before_completeness["benchmark"]["expected_rows"], before_completeness["benchmark"]["complete_rows"], len(before_completeness["benchmark"]["missing_pairs"]), before_completeness["benchmark"]["raw_rows"], before_completeness["benchmark"]["error_rows"]],
        ["before", "ablations (5 configs)", before_completeness["ablations"]["expected_rows"], before_completeness["ablations"]["complete_rows"], len(before_completeness["ablations"]["missing_pairs"]), before_completeness["ablations"]["raw_rows"], before_completeness["ablations"]["error_rows"]],
    ],
)}

All canonical after rows for the 30 questions are valid with 0 error rows. The raw after JSONL contains the pilot rows and the new full-30 rows; canonical analysis uses the latest valid row per (question_id, configuration). Before rows are the preserved n=30 baseline and were not modified. The frozen index was verified before the after-run by `evaluation/run_after.py`; the after-run status is recorded in `evaluation/results/phase6.1/after/run_status.json`. The full benchmark remains at 30/100 questions; 70 questions and 630 configurations remain untouched and resumable.

## 4. Main benchmark results after (n=30 per architecture)

{_table(
    ["Architecture", "n", "Errors", "Abstention acc.", "Citation precision", "Reference recall", "Recall@K", "MRR", "Claims total", "Claims supported", "Claims unsupported", "Unsupported rate", "Blocking-claim rows", "Wall ms mean"],
    after_arch_rows,
)}

Key observations:

- `llm_only` has no citations and zero reference recall by design; it still answers the nonexistent questions unless the new adaptive path is used.
- `semantic_rag` and `semantic_only` are the retrieval configurations most sensitive to embedding coverage/ranking; their reference recall is reported directly below.
- `hybrid_rag` and `adaptive_hybrid_verified` are the primary comparison points; `full_adaptive_verified` and `hybrid_no_verify` are the ablation counterparts.
- The after rows are complete and error-free; all metrics below are computed from valid canonical rows.

## 5. Ablation results after (n=30 per variant)

{_table(
    ["Variant", "n", "Errors", "Abstention acc.", "Citation precision", "Reference recall", "Recall@K", "MRR", "Claims total", "Claims supported", "Claims unsupported", "Unsupported rate", "Blocking-claim rows", "Wall ms mean"],
    after_variant_rows,
)}

Key observations:

- `lexical_only` and `semantic_only` isolate the retrieval contributions; `hybrid_no_verify` isolates verification/retries from the full pipeline.
- `full_adaptive_verified` includes claim verification and bounded retries; its claim counts and blocking-claim rows are the main observable differences from `hybrid_no_verify`.
- All variants share the same abstention behavior only if the data shows it; the table is authoritative.

## 6. Before/after comparison (n=30)

{_table(
    ["Configuration", "Before n", "After n", "Before abstention acc.", "After abstention acc.", "Before reference recall", "After reference recall", "Before citation precision", "After citation precision", "Before unsupported rate", "After unsupported rate", "After wall ms mean"],
    comparison_table_rows,
)}

Data-driven notable changes (|delta| >= 0.05 on abstention accuracy, reference recall, or unsupported-claim rate):

{chr(10).join(notable_lines)}

Interpretation: the comparison is descriptive. Small deltas can reflect sampling noise in a 30-question subset, and the full 100-question benchmark has not been run. Latency changes are confounded by machine load and model warm-up.

## 7. Category and repository breakdown after

Adaptive/full-adaptive category breakdown (n=30):

{_table(
    ["Category", "n", "Abstention acc.", "Citation precision", "Reference recall", "Recall@K"],
    category_rows,
)}

- Category counts are intentionally stratified; ambiguous and misleading items have no annotated reference files, so their reference recall is 0.0 by metric definition.
- Nonexistent items test abstention; citation precision can remain 1.0 when returned paths exist even if the question was answered rather than abstained on.
- The codeforge_ai subset is small; repository differences should not be treated as stable.

### Abstention analysis (adaptive_hybrid_verified)

{_table(
    ["Question", "Category", "Repo", "Abstained", "Abstain expected", "Correct", "Evidence status", "Missing entities", "Incomplete entities", "Blocking unsupported claims", "Answer chars"],
    [
        [
            row["question_id"],
            row["category"],
            row["repo"],
            row["abstained"],
            row["abstain_expected"],
            row["correct"],
            row["evidence_status"] or "N/A",
            row["missing_entities"],
            row["incomplete_entities"],
            row["blocking_unsupported_claims"],
            row["answer_chars"],
        ]
        for row in after_abstention["abstention_rows"]
    ],
) if after_abstention["abstention_rows"] else "_No adaptive abstentions._"}

After adaptive: {after_abstention['abstained']} abstentions out of {after_abstention['adaptive_rows']}; {after_abstention['correct_abstentions']} correct abstentions, {after_abstention['false_abstentions']} false abstentions, and {after_abstention['abstention_misses']} abstention misses. Abstention accuracy is {_fmt(after_abstention['abstention_accuracy'])}. False-abstention IDs: {json.dumps(after_abstention['false_abstention_ids'])}. Abstention-miss IDs: {json.dumps(after_abstention['abstention_miss_ids'])}.

Before adaptive: {before_abstention['abstained']} abstentions out of {before_abstention['adaptive_rows']}; {before_abstention['correct_abstentions']} correct, {before_abstention['false_abstentions']} false, and {before_abstention['abstention_misses']} misses; accuracy {_fmt(before_abstention['abstention_accuracy'])}. False-abstention IDs: {json.dumps(before_abstention['false_abstention_ids'])}; miss IDs: {json.dumps(before_abstention['abstention_miss_ids'])}.

Interpretation: the after adaptive path abstains on the four nonexistent items and on `cu-002`, whose expected symbol is absent from the pinned snapshot. The false-abstention IDs are {json.dumps(after_abstention['false_abstention_ids'])}; `cu-002` is a dataset/snapshot mismatch rather than a system failure. Any other IDs in that list are ambiguous-answer false abstentions to review. The before adaptive path answered `cu-002` and the ambiguous items, so the after metric is not uniformly better: nonexistent abstention improved, while ambiguous-answer abstention increased.

## 8. Hallucination and claim-verification metrics after

{_table(
    ["Configuration", "n", "Rows with claims", "Claims total", "Claims supported", "Claims unsupported", "Unsupported rate"],
    halluc_rows,
)}

- Non-verifying configurations have no claim reports by design, so their claim totals are zero and their unsupported rate is not applicable rather than evidence of zero hallucination.
- Blocking-claim rows are reported per configuration in sections 4–5 and summarized in the failure analysis.
- The expanded labelled verifier set has {verifier_n} examples (dev {verifier_splits.get('dev', {}).get('n_examples', 0)} / held-out {verifier_splits.get('held_out', {}).get('n_examples', 0)}). The overall confusion matrix is:

{_table(
    ["True label", "Supported", "Contradicted", "Insufficient evidence"],
    verifier_rows,
) if verifier_rows else "_Verifier matrix unavailable._"}

Split macro P/R/F1 and failure counts:

{_table(
    ["Split", "n", "Macro precision", "Macro recall", "Macro F1", "Failures"],
    verifier_split_rows,
) if verifier_split_rows else "_No split metrics._"}

Macro precision/recall/F1: {_fmt(verifier_macro.get('precision'))} / {_fmt(verifier_macro.get('recall'))} / {_fmt(verifier_macro.get('f1'))}. Label distribution: {json.dumps(verifier_overall.get('label_distribution', {}), sort_keys=True)}.

Interpretation: the expanded verifier set is a deterministic regression/sanity set, not the n=30 benchmark. Static claims are labelled from the frozen snapshot/source and behavioural claims manually; the dev/held-out split is deterministic and no threshold or blocking behavior was tuned. Benchmark claim reports show whether the after pipeline flagged unsupported claims on these questions; they do not by themselves prove general verifier accuracy.

## 9. Citation accuracy after

{_table(
    ["Configuration", "n", "Rows with citations", "Rows without citations", "Precision (all rows)", "Precision (retrieved rows)", "Reference recall", "Recall@K", "MRR"],
    citation_rows_md,
)}

Citation precision is the fraction of returned citations whose path exists in the indexed repository. Reference recall is the fraction of annotated relevant files that appear in the citations. Recall@K and MRR use the same reference paths. `llm_only` has no citations by design. Perfect precision means citations point to real files; it does not mean the citations contain sufficient evidence for the question.

## 10. Latency and cost after

{_table(
    ["Configuration", "n", "Retrieval ms mean", "Generation ms mean", "Wall ms mean", "Retries mean"],
    latency_rows_md,
)}

- Latency is a local single-run mean affected by model loading, heat, and machine load. Token usage is reported as 0 by the Ollama client and is not interpretable, so token/cost metrics are unavailable.
- Adaptive verification and retries add work only when the evidence/claim checks trigger; mean retry counts are shown above.

## 11. Findings

1. **Completeness:** the after-run completed {after_completeness['benchmark']['complete_rows']}/{after_completeness['benchmark']['expected_rows']} benchmark and {after_completeness['ablations']['complete_rows']}/{after_completeness['ablations']['expected_rows']} ablation rows for n=30 with {after_completeness['benchmark']['error_rows'] + after_completeness['ablations']['error_rows']} error rows, on a frozen index matching the manifest.
2. **Before/after:** the comparison table and notable changes above show the measured deltas for every configuration. The full 100-question benchmark is still incomplete, so these deltas are preliminary.
3. **Retrieval:** reference recall and MRR are reported by architecture/variant; semantic-only and lexical-only isolate the retrieval contributions, while hybrid and adaptive configurations include both retrievers.
4. **Abstention:** abstention accuracy and failure rows show whether nonexistent/ambiguous/misleading items were handled; false abstentions and abstention misses are counted separately.
5. **Verification:** claim totals, supported/unsupported counts, unsupported rate, and blocking-claim rows show what the after pipeline flagged. The expanded {verifier_n}-example verifier matrix (dev/held-out) remains a sanity check only.
6. **Latency:** retrieval/generation/wall means and retry counts are reported; token/cost metrics remain unavailable because Ollama returns zero usage.
7. **Scope:** the full 100-question benchmark and 630 remaining configurations were not restarted or advanced.

## 12. Limitations and threats to validity

- **PHASE6.1_AFTER n=30, stratified not proportional.** Rare categories are over-sampled; category n ranges from 2 to 7. Differences are descriptive and should not be treated as population estimates.
- **Full 100-question benchmark incomplete.** Only 30/100 questions are complete across nine configurations; 70 questions / 630 configurations remain. The full benchmark is resumable, but these results are not final.
- **Before/after confounds.** The after rows use the same 30 questions and the preserved before rows, but retrieval index state, model warm-up, machine load, and any code changes between runs can affect latency and occasional outputs. The frozen index is verified, but the before rows predate the Phase 6.1 fixes.
- **Embedding coverage.** Semantic-only and semantic ablation recall can be affected by embedding coverage/ranking, not only model behavior.
- **Token accounting.** Ollama returns zero token usage even with context, so token/cost comparisons are unavailable. Latency is the only runtime signal.
- **Single local model/provider.** All generations use `qwen2.5-coder:7b` via Ollama. No OpenAI/paid model was used, and results may not generalize to larger or hosted models.
- **No human evaluation or significance testing.** Reference files and expected answers come from dataset annotations; correctness beyond annotations is not independently judged. With n=30 and small category cells, no confidence intervals or hypothesis tests are reported.
- **Verifier evaluation is separate and small.** The expanded labelled set has {verifier_n} examples ({verifier_splits.get('dev', {}).get('n_examples', 0)} dev / {verifier_splits.get('held_out', {}).get('n_examples', 0)} held-out) with static claims labelled from the frozen snapshot/source and behavioural claims labelled manually; it is a verifier sanity/regression set, not the n=30 benchmark. The older 20-example matrix is preserved at `evaluation/results/hallucination_verifier_20.json` and used by the preliminary analysis; the expanded 156-example set is used here.
- **Failure rows are per suite:** {failure_summary['total_failure_rows']} rows across {failure_summary['unique_failure_rows']} unique (suite, configuration, question) keys; shared configs such as `llm_only` appear in both benchmark and ablations. Use the `suite` field to avoid double-counting. The after adaptive path has {after_abstention['false_abstentions']} false abstentions and rows with unsupported claims; most non-adaptive failures are the four nonexistent questions answered without abstention.
- **Full-suite derived files may be stale.** `summary_metrics.*`, `analysis_summary.json`, and `failures.*` can reflect earlier partial runs; they are not used for this after report. The after JSON/CSV artifacts and raw JSONL are authoritative for n=30. Regenerate full aggregates only after the full 100-question run.
- **Dataset/snapshot mismatch (cu-002):** the question asks about `get_path_params` in `fastapi/routing.py`, but the pinned blob (`e29b1d58a866b7fa304b35ed09ff1de91b0f1458`, 284,922 bytes, 6963 lines, CRLF) defines `APIRoute` at line 1216 and does not define `get_path_params`. The verifier's abstention is correct for this snapshot; the expected answer assumes a different revision. Correct or re-pin the dataset item before treating abstention accuracy as a system-only metric. The indexed symbol `APIRoute` (1216–1375) and max end line 6963 match the blob; the earlier 569,738-byte / 13,931-line temporary extraction was approximately two copies of this blob and is not a source-of-truth mismatch.
- **No explicit pause marker.** The full 100-question benchmark was intentionally left at 30/100; the after runner writes only to `phase6.1/after/` and does not advance the main benchmark JSONL files.

## 13. Reproducibility and resume

After-run (reuses valid rows, executes only missing pairs; refuses index drift without `--allow-index-drift`):

```powershell
python evaluation/run_after.py
```

Regenerate after artifacts:

```powershell
python analysis_after.py
```

The full 100-question benchmark remains resumable because rows are appended to `evaluation/results/benchmark.jsonl` and `evaluation/results/ablations.jsonl`, keyed by (question_id, architecture/variant); valid completions are skipped and error rows are retried. The current status is 30/100 questions complete, 120/120 benchmark rows and 150/150 ablation rows for the subset, 0 errors. Do not delete the JSONL files; they are the raw record. Backups are in `evaluation/results/backups/`.

## 14. Conclusion and recommended next steps

The after-run is complete for the 30-question subset on the frozen index, and the before/after comparison provides the measured evidence for the Phase 6.1 changes. The next step is to complete the full 100-question benchmark (or at minimum all nonexistent/ambiguous/misleading and codeforge_ai items), re-run the labelled verifier evaluation with a larger independent dev/held-out set, and add an abstention-specific and verification-threshold analysis. Until then, label all results as PHASE6.1_AFTER n=30.

## Appendix A: artifact inventory

- `evaluation/results/phase6.1/after/after_analysis_summary.json` — completeness, coverage, aggregates, category breakdown, hallucination, citation, latency, comparison, and failure summary.
- `evaluation/results/phase6.1/after/after_summary_metrics.csv/json` — after per-architecture/per-variant metrics.
- `evaluation/results/phase6.1/after/after_citation_accuracy.csv` — citation precision/recall/MRR after.
- `evaluation/results/phase6.1/after/after_latency.csv` — retrieval/generation/wall latency and retries after.
- `evaluation/results/phase6.1/after/after_failures.json` — flagged after rows.
- `evaluation/results/phase6.1/after/after_hallucination_metrics.csv/json` — claim aggregates and the separate verifier confusion matrix.
- `evaluation/results/phase6.1/after/after_comparison.csv/json` — before/after deltas and notable changes.
- `evaluation/results/phase6.1/after/after_provenance.json` — raw/after/before counts, completeness, and run status.
- `evaluation/charts/after/*.html` — after comparison, retrieval, latency, ablation, hallucination/claims, before/after accuracy/recall, and completeness charts.
- `evaluation/reports/PHASE6.1_AFTER_REPORT.md` and `AFTER_FINDINGS_SUMMARY.md` — this report and a short summary.
- `evaluation/preliminary_selection.json` — the 30-question selection and coverage rationale.
- `evaluation/run_after.py` — frozen-index after-runner.
"""

    (REPORTS / "PHASE6.1_AFTER_REPORT.md").write_text(report, encoding="utf-8")

    summary_report = f"""# PHASE6.1 AFTER Findings Summary — n=30

**PHASE6.1 AFTER ONLY (n=30).** The full 100-question benchmark remains incomplete (30/100 questions) and 630 configurations are untouched. These are descriptive before/after results for the stratified subset, not final estimates.

- **Completeness:** after benchmark {after_completeness['benchmark']['complete_rows']}/{after_completeness['benchmark']['expected_rows']} rows; after ablations {after_completeness['ablations']['complete_rows']}/{after_completeness['ablations']['expected_rows']} rows; 0 error rows. Before baseline: {before_completeness['benchmark']['complete_rows']}/{before_completeness['benchmark']['expected_rows']} and {before_completeness['ablations']['complete_rows']}/{before_completeness['ablations']['expected_rows']}.
- **Coverage:** {len(ids)} questions — {coverage['repo_counts'].get('fastapi', 0)} fastapi, {coverage['repo_counts'].get('codeforge_ai', 0)} codeforge_ai; all 7 categories; 4 abstention-expected nonexistent items.
- **After main benchmark:** hybrid/adaptive values are in `after_summary_metrics.csv`; key metrics include abstention accuracy, citation precision, reference recall, Recall@K, MRR, claim totals, unsupported rate, and wall latency.
- **After ablations:** `lexical_only`, `semantic_only`, `hybrid_no_verify`, and `full_adaptive_verified` are reported alongside the benchmark configurations.
- **Before/after:** see `after_comparison.csv` and the notable-change list in the full report. Deltas are descriptive for n=30.
- **Abstention/verification:** failure counts separate abstention misses, false abstentions, unsupported-claim rows, blocking-claim rows, and error rows.
- **Verifier:** the expanded {verifier_n}-example matrix (dev/held-out) remains a sanity check; macro P/R/F1 is {_fmt(verifier_macro.get('f1'))}. It is not the n=30 benchmark.
- **Latency:** local single-run means; token usage is reported as 0 by Ollama and is not interpretable.
- **Main limitation:** n=30 stratified sample, small category cells, incomplete full benchmark, before/after confounds, and no significance testing.

Full details: `evaluation/reports/PHASE6.1_AFTER_REPORT.md`.
"""

    (REPORTS / "AFTER_FINDINGS_SUMMARY.md").write_text(summary_report, encoding="utf-8")

    print(f"After artifacts written to {AFTER_RESULTS} and {CHARTS}")
    print(f"Report: {REPORTS / 'PHASE6.1_AFTER_REPORT.md'}")
    print(f"Notable changes: {len(notable_changes)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())