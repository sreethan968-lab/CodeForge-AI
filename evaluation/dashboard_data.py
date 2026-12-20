"""Build research-dashboard payloads from resumable evaluation JSONL results.

The dashboard must never invent metrics. This module loads the canonical latest
valid row per (question_id, configuration), computes deterministic aggregates,
bootstrap confidence intervals, abstention/claim confusion matrices, failure
analysis, before/after deltas, correction metadata, and experiment progress.
Full snippets/revisions/traces are kept in the raw rows and served by the
detail endpoint; list payloads use compact summaries.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import sqlite3
import statistics
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable, TypeVar

ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "evaluation" / "results"
CORRECTIONS_PATH = ROOT / "evaluation" / "dataset_corrections.json"
SPLITS_PATH = ROOT / "evaluation" / "splits.json"
VERIFIER_PATH = RESULTS / "hallucination_verifier.json"
PHASE61_AFTER = RESULTS / "phase6.1" / "after"
PHASE61_PRELIMINARY_BENCH = RESULTS / "benchmark.jsonl"
PHASE61_PRELIMINARY_ABLATIONS = RESULTS / "ablations.jsonl"

T = TypeVar("T")
CONFIDENCE = 0.95
BOOTSTRAP_ITERATIONS = 800
PAIRED_BOOTSTRAP_ITERATIONS = 600
BOOTSTRAP_SEED = 20261220
ADAPTIVE_CONFIGS = {"adaptive_hybrid_verified", "full_adaptive_verified"}


def _utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _load_json(path: Path) -> dict[str, Any] | list[Any] | None:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict):
            rows.append(row)
    return rows


def _load_splits() -> dict[str, Any]:
    data = _load_json(SPLITS_PATH)
    if isinstance(data, dict):
        return data
    return {"development": [], "held_out": []}


def _split_for(question_id: str, splits: dict[str, Any]) -> str:
    if question_id in set(splits.get("held_out", [])):
        return "held_out"
    return "development"


def _valid_rows(
    rows: Iterable[dict[str, Any]],
    config_key: str,
    experiment_version: str | None = None,
) -> list[dict[str, Any]]:
    valid: list[dict[str, Any]] = []
    for row in rows:
        if experiment_version and row.get("experiment_version") not in (None, experiment_version):
            continue
        if row.get("error"):
            continue
        if not row.get("abstained") and not (row.get("answer") or "").strip():
            continue
        valid.append(row)
    return valid


def _canonical(
    rows: Iterable[dict[str, Any]],
    config_key: str,
    experiment_version: str | None = None,
) -> dict[tuple[str, str], dict[str, Any]]:
    best: dict[tuple[str, str], dict[str, Any]] = {}
    for row in _valid_rows(rows, config_key, experiment_version):
        key = (str(row["question_id"]), str(row[config_key]))
        previous = best.get(key)
        if previous is None or str(row.get("timestamp", "")) >= str(previous.get("timestamp", "")):
            best[key] = row
    return best


def _load_experiment(experiment: str) -> tuple[Path, dict[str, Any], dict[str, Any]]:
    manifest: dict[str, Any] = {}
    status: dict[str, Any] = {}
    if experiment in {"phase6.1", "phase6.1-after", "after"}:
        directory = PHASE61_AFTER
    else:
        directory = RESULTS / experiment
        manifest = _load_json(directory / "manifest.json")
        status = _load_json(directory / "run_status.json")
        version = None
        if isinstance(manifest, dict):
            version = manifest.get("experiment_version")
        elif isinstance(status, dict):
            version = status.get("experiment_version")
    return directory, manifest if isinstance(manifest, dict) else {}, status if isinstance(status, dict) else {}


def _suite_rows(directory: Path, experiment_version: str | None) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    benchmark_raw = _load_jsonl(directory / "benchmark.jsonl")
    ablation_raw = _load_jsonl(directory / "ablations.jsonl")
    normalized_ablations = [
        {**row, "variant": row.get("variant") or row.get("architecture")}
        for row in ablation_raw
    ]
    benchmark = _canonical(benchmark_raw, "architecture", experiment_version)
    ablations = _canonical(normalized_ablations, "variant", experiment_version)
    benchmark_rows = [dict(row, suite="benchmark", config=row["architecture"]) for row in benchmark.values()]
    ablation_rows = [dict(row, suite="ablations", config=row["variant"]) for row in ablations.values()]
    return benchmark_rows, ablation_rows


def _row_values(row: dict[str, Any]) -> dict[str, Any]:
    """Normalize a row for metric computation, filling stable defaults."""
    abstained = bool(row.get("abstained"))
    expected = bool(row.get("abstain_expected"))
    correct = row.get("abstention_correct")
    if correct is None:
        correct = abstained == expected
    claims_total = int(row.get("claims_total") or 0)
    claims_supported = int(row.get("claims_supported") or 0)
    claims_unsupported = int(row.get("claims_unsupported") or 0)
    citations = row.get("citations") or []
    evidence = row.get("evidence") or {}
    evidence_citations = evidence.get("citations") or []
    return {
        "abstained": abstained,
        "abstain_expected": expected,
        "abstention_correct": bool(correct),
        "citation_precision": float(row.get("citation_precision") or 0.0),
        "reference_recall": float(row.get("reference_recall") or 0.0),
        "recall_at_k": float(row.get("recall_at_k") or 0.0),
        "mrr": float(row.get("mrr") or 0.0),
        "claims_total": claims_total,
        "claims_supported": claims_supported,
        "claims_unsupported": claims_unsupported,
        "has_blocking_unsupported_claims": bool(row.get("has_blocking_unsupported_claims")),
        "retry_count": int(row.get("retry_count") or 0),
        "wall_ms": float(row.get("wall_ms") or 0.0),
        "retrieval_ms": float(row.get("retrieval_ms") or 0.0),
        "generation_ms": float(row.get("generation_ms") or 0.0),
        "citation_count": len(citations),
        "evidence_citation_count": len(evidence_citations),
        "has_evidence": bool(evidence_citations) or bool(citations),
        "trace_steps": len(evidence.get("retrieval_trace") or row.get("retrieval_trace") or []),
        "error": row.get("error"),
    }


def _mean(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 6) if values else None


def _median(values: list[float]) -> float | None:
    return round(statistics.median(values), 3) if values else None


def _p95(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1)))))
    return round(ordered[index], 3)


def _wilson(success: int, total: int, z: float = 1.959963984540054) -> tuple[float, float] | None:
    if total <= 0:
        return None
    p = success / total
    denominator = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    margin = z * math.sqrt((p * (1 - p) + z * z / (4 * total)) / total) / denominator
    return round(max(0.0, centre - margin), 6), round(min(1.0, centre + margin), 6)


def _bootstrap(
    values: list[float],
    statistic: Callable[[list[float]], float | None],
    iterations: int = BOOTSTRAP_ITERATIONS,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any] | None:
    usable = [value for value in values if value is not None]
    if len(usable) < 2:
        estimate = statistic(usable)
        return {
            "estimate": round(estimate, 6) if estimate is not None else None,
            "ci_low": None,
            "ci_high": None,
            "confidence": CONFIDENCE,
            "method": "none (n<2)",
            "n": len(usable),
        }
    rng = random.Random(seed)
    estimates: list[float] = []
    for _ in range(iterations):
        sample = [usable[rng.randrange(len(usable))] for _ in usable]
        value = statistic(sample)
        if value is not None:
            estimates.append(value)
    if not estimates:
        return None
    estimates.sort()
    low = estimates[max(0, int((1 - CONFIDENCE) / 2 * len(estimates)))]
    high = estimates[min(len(estimates) - 1, int((1 + CONFIDENCE) / 2 * len(estimates)) - 1)]
    return {
        "estimate": round(statistic(usable) or 0.0, 6) if statistic(usable) is not None else None,
        "ci_low": round(low, 6),
        "ci_high": round(high, 6),
        "confidence": CONFIDENCE,
        "method": f"bootstrap_rows ({iterations} iterations, seed {seed})",
        "n": len(usable),
    }


def _bootstrap_rows(
    rows: list[dict[str, Any]],
    statistic: Callable[[list[dict[str, Any]]], float | None],
    iterations: int = BOOTSTRAP_ITERATIONS,
    seed: int = BOOTSTRAP_SEED,
) -> dict[str, Any] | None:
    usable = [row for row in rows if row is not None]
    if len(usable) < 2:
        estimate = statistic(usable)
        return {
            "estimate": round(estimate, 6) if estimate is not None else None,
            "ci_low": None,
            "ci_high": None,
            "confidence": CONFIDENCE,
            "method": "none (n<2)",
            "n": len(usable),
        }
    rng = random.Random(seed)
    estimates: list[float] = []
    for _ in range(iterations):
        sample = [usable[rng.randrange(len(usable))] for _ in usable]
        value = statistic(sample)
        if value is not None:
            estimates.append(value)
    if not estimates:
        return None
    estimates.sort()
    low = estimates[max(0, int((1 - CONFIDENCE) / 2 * len(estimates)))]
    high = estimates[min(len(estimates) - 1, int((1 + CONFIDENCE) / 2 * len(estimates)) - 1)]
    return {
        "estimate": round(statistic(usable) or 0.0, 6) if statistic(usable) is not None else None,
        "ci_low": round(low, 6),
        "ci_high": round(high, 6),
        "confidence": CONFIDENCE,
        "method": f"bootstrap_rows ({iterations} iterations, seed {seed})",
        "n": len(usable),
    }


def _aggregate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    values = [_row_values(row) for row in rows]
    n = len(values)
    if n == 0:
        return {
            "n": 0,
            "errors": 0,
            "abstained": 0,
            "abstention_accuracy": None,
            "citation_precision_mean": None,
            "reference_recall_mean": None,
            "recall_at_k_mean": None,
            "mrr_mean": None,
            "claims_total": 0,
            "claims_supported": 0,
            "claims_unsupported": 0,
            "unsupported_claim_rate": None,
            "rows_with_blocking_unsupported_claims": 0,
            "rows_with_citations": 0,
            "rows_with_evidence": 0,
            "retry_rows": 0,
            "retry_count_mean": None,
            "wall_ms_mean": None,
            "wall_ms_median": None,
            "wall_ms_p95": None,
            "retrieval_ms_mean": None,
            "generation_ms_mean": None,
        }
    correct = sum(1 for value in values if value["abstention_correct"])
    abstained = sum(1 for value in values if value["abstained"])
    rows_with_citations = sum(1 for value in values if value["citation_count"] > 0)
    rows_with_evidence = sum(1 for value in values if value["has_evidence"])
    retry_rows = sum(1 for value in values if value["retry_count"] > 0)
    claims_total = sum(value["claims_total"] for value in values)
    claims_supported = sum(value["claims_supported"] for value in values)
    claims_unsupported = sum(value["claims_unsupported"] for value in values)
    blocking_rows = sum(
        1 for value in values if value["has_blocking_unsupported_claims"]
    )
    return {
        "n": n,
        "errors": sum(1 for row in rows if row.get("error")),
        "abstained": abstained,
        "abstention_accuracy": _bootstrap(
            [float(value["abstention_correct"]) for value in values],
            lambda sample: _mean(sample),
        ),
        "citation_precision_mean": _bootstrap(
            [value["citation_precision"] for value in values],
            lambda sample: _mean(sample),
        ),
        "reference_recall_mean": _bootstrap(
            [value["reference_recall"] for value in values],
            lambda sample: _mean(sample),
        ),
        "recall_at_k_mean": _bootstrap(
            [value["recall_at_k"] for value in values],
            lambda sample: _mean(sample),
        ),
        "mrr_mean": _bootstrap(
            [value["mrr"] for value in values],
            lambda sample: _mean(sample),
        ),
        "claims_total": claims_total,
        "claims_supported": claims_supported,
        "claims_unsupported": claims_unsupported,
        "unsupported_claim_rate": _bootstrap_rows(
            values,
            lambda sample: (
                round(
                    sum(value["claims_unsupported"] for value in sample)
                    / max(1, sum(value["claims_total"] for value in sample)),
                    6,
                )
                if sum(value["claims_total"] for value in sample)
                else None
            ),
        )
        if claims_total
        else None,
        "rows_with_blocking_unsupported_claims": blocking_rows,
        "rows_with_citations": rows_with_citations,
        "rows_with_evidence": rows_with_evidence,
        "retry_rows": retry_rows,
        "retry_count_mean": _bootstrap(
            [float(value["retry_count"]) for value in values],
            lambda sample: _mean(sample),
        ),
        "wall_ms_mean": _bootstrap(
            [value["wall_ms"] for value in values],
            lambda sample: _mean(sample),
        ),
        "wall_ms_median": _bootstrap(
            [value["wall_ms"] for value in values],
            lambda sample: _median(sample),
        ),
        "wall_ms_p95": _bootstrap(
            [value["wall_ms"] for value in values],
            lambda sample: _p95(sample),
        ),
        "retrieval_ms_mean": _bootstrap(
            [value["retrieval_ms"] for value in values],
            lambda sample: _mean(sample),
        ),
        "generation_ms_mean": _bootstrap(
            [value["generation_ms"] for value in values],
            lambda sample: _mean(sample),
        ),
        "counts": {
            "correct_abstentions": sum(
                1
                for value in values
                if value["abstained"] and value["abstain_expected"]
            ),
            "false_abstentions": sum(
                1
                for value in values
                if value["abstained"] and not value["abstain_expected"]
            ),
            "abstention_misses": sum(
                1
                for value in values
                if not value["abstained"] and value["abstain_expected"]
            ),
            "correct_answers": sum(
                1
                for value in values
                if not value["abstained"] and not value["abstain_expected"]
            ),
        },
    }


def _abstention_confusion(rows: list[dict[str, Any]]) -> dict[str, Any]:
    values = [_row_values(row) for row in rows]
    tp = sum(1 for value in values if value["abstained"] and value["abstain_expected"])
    fp = sum(1 for value in values if value["abstained"] and not value["abstain_expected"])
    fn = sum(1 for value in values if not value["abstained"] and value["abstain_expected"])
    tn = sum(1 for value in values if not value["abstained"] and not value["abstain_expected"])
    precision = tp / (tp + fp) if (tp + fp) else None
    recall = tp / (tp + fn) if (tp + fn) else None
    f1 = (
        2 * precision * recall / (precision + recall)
        if precision is not None and recall is not None and (precision + recall) > 0
        else None
    )
    accuracy = (tp + tn) / len(values) if values else None
    return {
        "matrix": {
            "predicted_abstain": {"actual_abstain": tp, "actual_answer": fp},
            "predicted_answer": {"actual_abstain": fn, "actual_answer": tn},
        },
        "support": {"abstain": tp + fn, "answer": fp + tn, "total": len(values)},
        "precision": round(precision, 6) if precision is not None else None,
        "recall": round(recall, 6) if recall is not None else None,
        "f1": round(f1, 6) if f1 is not None else None,
        "accuracy": round(accuracy, 6) if accuracy is not None else None,
        "positive_class": "abstain",
    }


def _claim_confusion_from_verifier() -> dict[str, Any] | None:
    data = _load_json(VERIFIER_PATH)
    if not isinstance(data, dict):
        return None
    overall = data.get("overall") if isinstance(data.get("overall"), dict) else data
    matrix = overall.get("confusion_matrix")
    if not isinstance(matrix, dict):
        return None
    return {
        "source": "evaluation/results/hallucination_verifier.json",
        "n_examples": overall.get("n_examples", data.get("n_examples")),
        "confusion_matrix": matrix,
        "per_class": overall.get("per_class"),
        "macro": overall.get("macro"),
        "by_split": data.get("by_split"),
    }


def _failure_reasons(row: dict[str, Any]) -> list[str]:
    values = _row_values(row)
    reasons: list[str] = []
    if row.get("error"):
        reasons.append(f"error: {row['error'][:200]}")
    if values["abstain_expected"] and not values["abstained"]:
        reasons.append("abstention_miss")
    if not values["abstain_expected"] and values["abstained"]:
        reasons.append("false_abstention")
    if values["claims_unsupported"] > 0:
        reasons.append(
            f"unsupported_claims ({values['claims_unsupported']}/{values['claims_total']})"
        )
    if values["has_blocking_unsupported_claims"]:
        reasons.append("blocking_unsupported_claims")
    if not values["abstained"] and not (row.get("answer") or "").strip() and not row.get("error"):
        reasons.append("empty_answer")
    return reasons


def _failure_summary(
    rows: list[dict[str, Any]], limit: int = 200
) -> dict[str, Any]:
    failures: list[dict[str, Any]] = []
    for row in rows:
        reasons = _failure_reasons(row)
        if not reasons:
            continue
        failures.append(
            {
                "question_id": row.get("question_id"),
                "config": row.get("config") or row.get("architecture") or row.get("variant"),
                "suite": row.get("suite"),
                "repo": row.get("repo"),
                "category": row.get("category"),
                "split": row.get("split"),
                "reasons": reasons,
                "abstained": row.get("abstained"),
                "abstain_expected": row.get("abstain_expected"),
                "claims_total": row.get("claims_total"),
                "claims_unsupported": row.get("claims_unsupported"),
                "answer_chars": len(row.get("answer") or ""),
                "correction_id": row.get("correction_id"),
                "question_original": row.get("question_original"),
            }
        )
    by_reason = Counter(
        reason
        for failure in failures
        for reason in failure["reasons"]
        if not reason.startswith("error:")
    )
    return {
        "total_failure_rows": len(failures),
        "by_reason": dict(sorted(by_reason.items())),
        "by_config": dict(sorted(Counter(f["config"] for f in failures).items())),
        "by_suite": dict(sorted(Counter(f["suite"] for f in failures).items())),
        "false_abstentions": sum(
            1 for f in failures if "false_abstention" in f["reasons"]
        ),
        "abstention_misses": sum(
            1 for f in failures if "abstention_miss" in f["reasons"]
        ),
        "unsupported_claim_rows": sum(
            1 for f in failures if any(r.startswith("unsupported_claims") for r in f["reasons"])
        ),
        "blocking_claim_rows": sum(
            1 for f in failures if "blocking_unsupported_claims" in f["reasons"]
        ),
        "error_rows": sum(1 for f in failures if any(r.startswith("error:") for r in f["reasons"])),
        "examples": failures[:limit],
    }


def _question_summaries(
    rows: list[dict[str, Any]], splits: dict[str, Any]
) -> list[dict[str, Any]]:
    summaries: list[dict[str, Any]] = []
    for row in rows:
        values = _row_values(row)
        summaries.append(
            {
                "question_id": row.get("question_id"),
                "config": row.get("config"),
                "suite": row.get("suite"),
                "repo": row.get("repo"),
                "category": row.get("category"),
                "split": row.get("split") or _split_for(str(row.get("question_id")), splits),
                "correction_id": row.get("correction_id"),
                "question_original": row.get("question_original"),
                "question": row.get("question"),
                "abstained": values["abstained"],
                "abstain_expected": values["abstain_expected"],
                "abstention_correct": values["abstention_correct"],
                "citation_precision": values["citation_precision"],
                "reference_recall": values["reference_recall"],
                "recall_at_k": values["recall_at_k"],
                "mrr": values["mrr"],
                "claims_total": values["claims_total"],
                "claims_supported": values["claims_supported"],
                "claims_unsupported": values["claims_unsupported"],
                "has_blocking_unsupported_claims": values["has_blocking_unsupported_claims"],
                "retry_count": values["retry_count"],
                "wall_ms": values["wall_ms"],
                "retrieval_ms": values["retrieval_ms"],
                "generation_ms": values["generation_ms"],
                "citation_count": values["citation_count"],
                "evidence_citation_count": values["evidence_citation_count"],
                "has_evidence": values["has_evidence"],
                "trace_steps": values["trace_steps"],
                "error": row.get("error"),
                "answer_chars": len(row.get("answer") or ""),
                "has_answer": bool((row.get("answer") or "").strip()),
            }
        )
    return summaries


def _group_by(
    rows: list[dict[str, Any]], key: str
) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped[str(row.get(key) or "unknown")].append(row)
    return dict(grouped)


def _by_dimension(
    rows: list[dict[str, Any]], key: str
) -> dict[str, dict[str, Any]]:
    return {
        name: _aggregate(group)
        for name, group in sorted(_group_by(rows, key).items())
    }


def _paired_before_after(
    before_rows: list[dict[str, Any]],
    after_rows: list[dict[str, Any]],
    metric: str,
    iterations: int = PAIRED_BOOTSTRAP_ITERATIONS,
) -> dict[str, Any]:
    before = {
        (str(row["question_id"]), str(row.get("config") or row.get("architecture"))): row
        for row in before_rows
    }
    after = {
        (str(row["question_id"]), str(row.get("config") or row.get("architecture"))): row
        for row in after_rows
    }
    common = sorted(set(before) & set(after))
    if not common:
        return {"metric": metric, "n_pairs": 0, "before": None, "after": None, "delta": None}
    before_values = [_metric_value(before[key], metric) for key in common]
    after_values = [_metric_value(after[key], metric) for key in common]
    pairs = [
        (b, a)
        for b, a in zip(before_values, after_values)
        if b is not None and a is not None
    ]
    if not pairs:
        return {"metric": metric, "n_pairs": 0, "before": None, "after": None, "delta": None}
    deltas = [after - before for before, after in pairs]
    rng = random.Random(BOOTSTRAP_SEED + 1)
    estimates: list[float] = []
    for _ in range(iterations):
        sample = [deltas[rng.randrange(len(deltas))] for _ in deltas]
        estimates.append(sum(sample) / len(sample))
    estimates.sort()
    low = estimates[max(0, int((1 - CONFIDENCE) / 2 * len(estimates)))]
    high = estimates[min(len(estimates) - 1, int((1 + CONFIDENCE) / 2 * len(estimates)) - 1)]
    return {
        "metric": metric,
        "n_pairs": len(pairs),
        "before": round(_mean([b for b, _ in pairs]) or 0.0, 6),
        "after": round(_mean([a for _, a in pairs]) or 0.0, 6),
        "delta": round(_mean(deltas) or 0.0, 6),
        "ci_low": round(low, 6),
        "ci_high": round(high, 6),
        "method": f"paired_bootstrap_question_ids ({iterations} iterations, seed {BOOTSTRAP_SEED + 1})",
    }


def _metric_value(row: dict[str, Any], metric: str) -> float | None:
    values = _row_values(row)
    mapping = {
        "abstention_accuracy": float(values["abstention_correct"]),
        "citation_precision": values["citation_precision"],
        "reference_recall": values["reference_recall"],
        "recall_at_k": values["recall_at_k"],
        "mrr": values["mrr"],
        "wall_ms": values["wall_ms"],
        "retry_count": float(values["retry_count"]),
    }
    if metric == "unsupported_claim_rate":
        total = values["claims_total"]
        return values["claims_unsupported"] / total if total else None
    return mapping.get(metric)


def _before_after(
    before_rows: list[dict[str, Any]], after_rows: list[dict[str, Any]]
) -> dict[str, Any]:
    metrics = [
        "abstention_accuracy",
        "citation_precision",
        "reference_recall",
        "recall_at_k",
        "mrr",
        "unsupported_claim_rate",
        "wall_ms",
        "retry_count",
    ]
    before_configs = {str(row.get("config")) for row in before_rows}
    after_configs = {str(row.get("config")) for row in after_rows}
    by_config: dict[str, dict[str, Any]] = {}
    for config in sorted(before_configs | after_configs):
        before_group = [row for row in before_rows if str(row.get("config")) == config]
        after_group = [row for row in after_rows if str(row.get("config")) == config]
        if not before_group or not after_group:
            continue
        by_config[config] = {
            "n_before": len(before_group),
            "n_after": len(after_group),
            "comparisons": [
                _paired_before_after(before_group, after_group, metric)
                for metric in metrics
            ],
        }
    return {
        "n_before": len(before_rows),
        "n_after": len(after_rows),
        "comparisons": [
            _paired_before_after(before_rows, after_rows, metric)
            for metric in metrics
        ],
        "by_config": by_config,
    }


def _corrections() -> dict[str, Any]:
    data = _load_json(CORRECTIONS_PATH)
    if not isinstance(data, dict):
        return {"version": "0.0.0", "corrections": []}
    return data


def _correction_version() -> str:
    data = _load_json(CORRECTIONS_PATH)
    return data.get("version", "0.0.0") if isinstance(data, dict) else "0.0.0"


def _experiments() -> list[dict[str, Any]]:
    candidates = [path for path in RESULTS.iterdir() if path.is_dir()]
    for base in list(candidates):
        if base.name == "phase6.2":
            candidates.extend(path for path in base.iterdir() if path.is_dir())
    experiments: list[dict[str, Any]] = []
    for directory in sorted(set(candidates), key=lambda path: str(path)):
        if not directory.is_dir():
            continue
        manifest = _load_json(directory / "manifest.json")
        status = _load_json(directory / "run_status.json")
        if not isinstance(manifest, dict) and not isinstance(status, dict):
            continue
        benchmark_rows = _load_jsonl(directory / "benchmark.jsonl")
        ablation_rows = _load_jsonl(directory / "ablations.jsonl")
        experiments.append(
            {
                "name": directory.name,
                "query": str(directory.relative_to(RESULTS)),
                "path": str(directory.relative_to(ROOT)),
                "experiment_version": (
                    manifest.get("experiment_version")
                    if isinstance(manifest, dict)
                    else status.get("experiment_version")
                ),
                "state": status.get("state") if isinstance(status, dict) else "unknown",
                "completed_pairs": status.get("completed_pairs") if isinstance(status, dict) else None,
                "expected_pairs": status.get("expected_pairs") if isinstance(status, dict) else None,
                "percent_complete": status.get("percent_complete") if isinstance(status, dict) else None,
                "eta_seconds": status.get("eta_seconds") if isinstance(status, dict) else None,
                "model": status.get("model") if isinstance(status, dict) else None,
                "index": status.get("index") if isinstance(status, dict) else None,
                "frozen_index": status.get("frozen_index") if isinstance(status, dict) else None,
                "benchmark_rows": len(benchmark_rows),
                "ablation_rows": len(ablation_rows),
            }
        )
    if not any(item["name"] == "phase6.1-after" for item in experiments):
        benchmark_rows = _load_jsonl(PHASE61_AFTER / "benchmark.jsonl")
        ablation_rows = _load_jsonl(PHASE61_AFTER / "ablations.jsonl")
        experiments.append(
            {
                "name": "phase6.1-after",
                "query": "phase6.1-after",
                "path": str(PHASE61_AFTER.relative_to(ROOT)),
                "experiment_version": None,
                "state": "complete",
                "completed_pairs": len(benchmark_rows) + len(ablation_rows),
                "expected_pairs": 270,
                "percent_complete": 1.0,
                "eta_seconds": 0,
                "model": None,
                "index": None,
                "frozen_index": None,
                "benchmark_rows": len(benchmark_rows),
                "ablation_rows": len(ablation_rows),
            }
        )
    return [item for item in experiments if item["name"] != "smoke"]


DASHBOARD_CACHE_VERSION = "phase9-dashboard-v1"


def _hash_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _dashboard_fingerprint(
    experiment: str,
    directory: Path,
    manifest: dict[str, Any],
    status: dict[str, Any],
) -> str:
    state = {
        key: status.get(key)
        for key in (
            "state",
            "completed_pairs",
            "expected_pairs",
            "paused",
            "lock",
            "experiment_version",
        )
    }
    digest = hashlib.sha256()
    digest.update(json.dumps(state, sort_keys=True, default=str).encode("utf-8"))
    for name in ("benchmark.jsonl", "ablations.jsonl", "status.json", "manifest.json"):
        path = directory / name
        digest.update(name.encode("utf-8"))
        digest.update(_hash_file(path).encode("utf-8") if path.exists() else b"missing")
    pause = directory / "pause.flag"
    digest.update(b"pause.flag")
    digest.update(_hash_file(pause).encode("utf-8") if pause.exists() else b"missing")
    return digest.hexdigest()


def build_dashboard_payload(experiment: str = "phase6.2") -> dict[str, Any]:
    directory, manifest, status = _load_experiment(experiment)
    fingerprint = _dashboard_fingerprint(experiment, directory, manifest, status)
    cache_path = directory / "dashboard_cache.json"
    try:
        cached = json.loads(cache_path.read_text(encoding="utf-8"))
        if (
            cached.get("version") == DASHBOARD_CACHE_VERSION
            and cached.get("fingerprint") == fingerprint
        ):
            return cached["payload"]
    except (json.JSONDecodeError, OSError, KeyError, TypeError):
        pass

    payload = _build_dashboard_payload_uncached(experiment)
    try:
        temporary = cache_path.with_suffix(".tmp")
        temporary.write_text(
            json.dumps(
                {
                    "version": DASHBOARD_CACHE_VERSION,
                    "fingerprint": fingerprint,
                    "payload": payload,
                },
                separators=(",", ":"),
                default=str,
            ),
            encoding="utf-8",
        )
        temporary.replace(cache_path)
    except OSError:
        pass
    return payload


def _build_dashboard_payload_uncached(experiment: str = "phase6.2") -> dict[str, Any]:
    directory, manifest, status = _load_experiment(experiment)
    experiment_version = (
        manifest.get("experiment_version")
        if isinstance(manifest, dict) and manifest.get("experiment_version")
        else status.get("experiment_version") if isinstance(status, dict) else None
    )
    benchmark_rows, ablation_rows = _suite_rows(directory, experiment_version)
    rows = benchmark_rows + ablation_rows
    splits = _load_splits()
    for row in rows:
        row.setdefault("split", _split_for(str(row.get("question_id")), splits))

    overall = _aggregate(rows)
    by_suite = {
        suite: _aggregate([row for row in rows if row.get("suite") == suite])
        for suite in ("benchmark", "ablations")
    }
    by_config = _by_dimension(rows, "config")
    by_suite_config = {
        suite: _by_dimension([row for row in rows if row.get("suite") == suite], "config")
        for suite in ("benchmark", "ablations")
    }
    by_category = _by_dimension(rows, "category")
    by_repo = _by_dimension(rows, "repo")
    by_split = _by_dimension(rows, "split")

    abstention = _abstention_confusion(rows)
    abstention_adaptive = _abstention_confusion(
        [row for row in rows if str(row.get("config")) in ADAPTIVE_CONFIGS]
    )
    abstention_by_config = {
        config: _abstention_confusion(group)
        for config, group in sorted(_group_by(rows, "config").items())
    }
    grouped_suite_config: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        grouped_suite_config[(str(row.get("suite")), str(row.get("config")))].append(row)
    abstention_by_suite_config = {
        f"{suite}:{config}": _abstention_confusion(group)
        for (suite, config), group in sorted(grouped_suite_config.items())
    }
    claim_confusion = _claim_confusion_from_verifier()
    failures = _failure_summary(rows)
    summaries = _question_summaries(rows, splits)
    before_benchmark = _canonical(
        _load_jsonl(PHASE61_AFTER / "benchmark.jsonl"), "architecture"
    )
    before_ablations = _canonical(
        _load_jsonl(PHASE61_AFTER / "ablations.jsonl"), "variant"
    )
    before_rows: list[dict[str, Any]] = []
    for row in before_benchmark.values():
        before_rows.append({**row, "suite": "benchmark", "config": row["architecture"]})
    for row in before_ablations.values():
        before_rows.append({**row, "suite": "ablations", "config": row["variant"]})
    before_after = _before_after(before_rows, rows)
    if isinstance(status, dict) and status:
        expected_pairs = status.get("expected_pairs", len(rows))
        completed_pairs = status.get("completed_pairs", len(rows))
        complete = status.get("complete")
    else:
        expected_pairs = 270 if experiment in {"phase6.1", "phase6.1-after", "after"} else len(rows)
        completed_pairs = len(rows)
        complete = experiment in {"phase6.1", "phase6.1-after", "after"} and len(rows) >= expected_pairs

    held_out_ids = status.get("held_out_question_ids") if isinstance(status, dict) else None
    if not isinstance(held_out_ids, list) and isinstance(manifest, dict):
        held_out_ids = manifest.get("held_out_question_ids")
    if not isinstance(held_out_ids, list):
        held_out_ids = _load_splits().get("held_out", [])
    return {
        "generated_at": _utc(),
        "experiment": {
            "name": experiment,
            "directory": str(directory.relative_to(ROOT)) if directory.exists() else None,
            "experiment_version": experiment_version,
            "state": status.get("state") if isinstance(status, dict) else "unknown",
            "mode": status.get("mode") if isinstance(status, dict) else None,
            "started_at": status.get("started_at") if isinstance(status, dict) else None,
            "updated_at": status.get("updated_at") if isinstance(status, dict) else None,
            "expected_pairs": expected_pairs,
            "completed_pairs": completed_pairs,
            "remaining_pairs": max(0, expected_pairs - completed_pairs),
            "complete": bool(complete),
            "percent_complete": round(completed_pairs / expected_pairs, 6) if expected_pairs else 0.0,
            "elapsed_seconds": status.get("elapsed_seconds") if isinstance(status, dict) else None,
            "rows_per_minute": status.get("rows_per_minute") if isinstance(status, dict) else None,
            "eta_seconds": status.get("eta_seconds") if isinstance(status, dict) else None,
            "current_pair": status.get("current_pair") if isinstance(status, dict) else None,
            "new_rows_this_run": status.get("new_rows_this_run") if isinstance(status, dict) else None,
            "error_rows_this_run": status.get("error_rows_this_run") if isinstance(status, dict) else None,
            "model": status.get("model") if isinstance(status, dict) else (manifest.get("model") if isinstance(manifest, dict) else None),
            "index": status.get("index") if isinstance(status, dict) else (manifest.get("index") if isinstance(manifest, dict) else None),
            "frozen_index": status.get("frozen_index") if isinstance(status, dict) else (manifest.get("frozen_index") if isinstance(manifest, dict) else None),
            "git_commit": status.get("git_commit") if isinstance(status, dict) else (manifest.get("git_commit") if isinstance(manifest, dict) else None),
            "dataset_correction_version": _correction_version(),
            "split_counts": status.get("split_counts") if isinstance(status, dict) else None,
            "held_out_question_ids": held_out_ids,
            "lock": status.get("lock") if isinstance(status, dict) else None,
            "pause_file": status.get("pause_file") if isinstance(status, dict) else None,
            "results": status.get("results") if isinstance(status, dict) else None,
        },
        "scope": {
            "questions": len({str(row.get("question_id")) for row in rows}),
            "configs": len({str(row.get("config")) for row in rows}),
            "config_pairs": len({(str(row.get("suite")), str(row.get("config"))) for row in rows}),
            "rows": len(rows),
            "expected_pairs": expected_pairs,
            "completed_pairs": completed_pairs,
            "complete": bool(complete),
            "is_preliminary": experiment in {"phase6.1", "phase6.1-after", "after"},
            "phase": "preliminary" if experiment in {"phase6.1", "phase6.1-after", "after"} else "final",
        },
        "summary": {
            "overall": overall,
            "by_suite": by_suite,
            "by_config": by_config,
            "by_suite_config": by_suite_config,
            "by_category": by_category,
            "by_repo": by_repo,
            "by_split": by_split,
            "abstention": abstention,
            "abstention_adaptive": abstention_adaptive,
            "abstention_by_config": abstention_by_config,
            "abstention_by_suite_config": abstention_by_suite_config,
            "claim_verification_confusion": claim_confusion,
            "failures": failures,
        },
        "questions": summaries,
        "before_after_phase61_after": before_after,
        "corrections": _corrections(),
        "experiments": _experiments(),
        "notes": [
            "Metrics are computed from canonical valid rows for the selected experiment version.",
            "Confidence intervals use deterministic row bootstrap (or paired bootstrap over question IDs for before/after deltas).",
            "Claim-verification N/A means the configuration does not run claim verification; zero claims is not evidence of zero hallucination.",
            "Full snippets, object IDs, retrieval traces, and evidence assessments are available per question/config via the detail endpoint.",
            "The 20 held-out questions are reported separately and were not used for pilot/algorithm tuning.",
        ],
    }


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", default="phase6.2")
    parser.add_argument("--output", default=None)
    args = parser.parse_args()
    payload = build_dashboard_payload(args.experiment)
    text = json.dumps(payload, indent=2, default=str)
    if args.output:
        Path(args.output).write_text(text, encoding="utf-8")
        print(f"Wrote {args.output}")
    else:
        print(text[:4000])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())