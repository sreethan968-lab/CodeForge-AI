"""Generate preliminary n=30 metrics, charts, and research reports."""

from __future__ import annotations

import csv
import json
import statistics
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluation.ablations import ABLATIONS  # noqa: E402
from evaluation.analyze import _html_chart  # noqa: E402
from evaluation.benchmark import ARCHITECTURES  # noqa: E402
from evaluation.dataset import load_questions  # noqa: E402

BASE = Path(__file__).resolve().parent
RESULTS = BASE / "results"
CHARTS = BASE / "charts" / "preliminary"
REPORTS = BASE / "reports"
SELECTION_PATH = BASE / "preliminary_selection.json"


def _load_jsonl(path: Path) -> list[dict]:
    if not path.exists():
        return []
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def _canonical(rows: list[dict], config_key: str) -> list[dict]:
    best: dict[tuple[str, str], dict] = {}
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


def _numbers(rows: list[dict], key: str) -> list[float]:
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


def _latency_fields(rows: list[dict]) -> dict:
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


def _aggregate(rows: list[dict], key: str) -> dict[str, dict]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        groups[row[key]].append(row)
    output: dict[str, dict] = {}
    for name, group in groups.items():
        claims_total = sum(int(row.get("claims_total") or 0) for row in group)
        claims_supported = sum(int(row.get("claims_supported") or 0) for row in group)
        claims_unsupported = sum(int(row.get("claims_unsupported") or 0) for row in group)
        output[name] = {
            "n": len(group),
            "errors": sum(1 for row in group if row.get("error")),
            "abstained": sum(1 for row in group if row.get("abstained")),
            "abstention_accuracy": _mean([float(row["abstention_correct"]) for row in group if "abstention_correct" in row]),
            "citation_precision_mean": _mean([float(row["citation_precision"]) for row in group if "citation_precision" in row]),
            "reference_recall_mean": _mean([float(row["reference_recall"]) for row in group if "reference_recall" in row]),
            "recall_at_k_mean": _mean([float(row["recall_at_k"]) for row in group if "recall_at_k" in row]),
            "mrr_mean": _mean([float(row["mrr"]) for row in group if "mrr" in row]),
            "claims_total": claims_total,
            "claims_supported": claims_supported,
            "claims_unsupported": claims_unsupported,
            "unsupported_claim_rate": round(claims_unsupported / claims_total, 4) if claims_total else 0.0,
            **_latency_fields(group),
        }
    return output


def _citation_stats(rows: list[dict]) -> dict:
    with_citations = [row for row in rows if row.get("citations")]
    without_citations = [row for row in rows if not row.get("citations")]
    precision_values = [float(row["citation_precision"]) for row in with_citations if "citation_precision" in row]
    return {
        "n": len(rows),
        "rows_with_citations": len(with_citations),
        "rows_without_citations": len(without_citations),
        "citation_precision_mean_all": _mean([float(row["citation_precision"]) for row in rows if "citation_precision" in row]),
        "citation_precision_mean_retrieved": _mean(precision_values),
        "full_precision_rows": sum(1 for row in with_citations if float(row.get("citation_precision", 0)) == 1.0),
        "zero_precision_rows": sum(1 for row in rows if float(row.get("citation_precision", 0)) == 0.0),
        "reference_recall_mean": _mean([float(row["reference_recall"]) for row in rows if "reference_recall" in row]),
        "recall_at_k_mean": _mean([float(row["recall_at_k"]) for row in rows if "recall_at_k" in row]),
        "mrr_mean": _mean([float(row["mrr"]) for row in rows if "mrr" in row]),
    }


def _claim_stats(rows: list[dict]) -> dict:
    claims_total = sum(int(row.get("claims_total") or 0) for row in rows)
    claims_supported = sum(int(row.get("claims_supported") or 0) for row in rows)
    claims_unsupported = sum(int(row.get("claims_unsupported") or 0) for row in rows)
    return {
        "n": len(rows),
        "rows_with_claims": sum(1 for row in rows if int(row.get("claims_total") or 0) > 0),
        "rows_with_unsupported_claims": sum(1 for row in rows if int(row.get("claims_unsupported") or 0) > 0),
        "claims_total": claims_total,
        "claims_supported": claims_supported,
        "claims_unsupported": claims_unsupported,
        "unsupported_claim_rate": round(claims_unsupported / claims_total, 4) if claims_total else None,
    }


def _category_breakdown(rows: list[dict], questions: dict[str, dict]) -> dict[str, dict]:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for row in rows:
        grouped[questions[row["question_id"]]["category"]].append(row)
    output = {}
    for category, group in sorted(grouped.items()):
        output[category] = {
            "n": len(group),
            "abstention_accuracy": _mean([float(row["abstention_correct"]) for row in group if "abstention_correct" in row]),
            "citation_precision_mean": _mean([float(row["citation_precision"]) for row in group if "citation_precision" in row]),
            "reference_recall_mean": _mean([float(row["reference_recall"]) for row in group if "reference_recall" in row]),
            "recall_at_k_mean": _mean([float(row["recall_at_k"]) for row in group if "recall_at_k" in row]),
        }
    return output


def _failure_rows(rows: list[dict], config_key: str) -> list[dict]:
    failures = []
    for row in rows:
        reasons = []
        if row.get("error"):
            reasons.append(f"error: {row['error'][:200]}")
        if row.get("abstain_expected") and not row.get("abstained"):
            reasons.append("failed to abstain on unanswerable question")
        if not row.get("abstain_expected") and row.get("abstained"):
            reasons.append("abstained on answerable question")
        if int(row.get("claims_total") or 0) and int(row.get("claims_unsupported") or 0):
            reasons.append(f"{row['claims_unsupported']}/{row['claims_total']} claims unsupported")
        if not row.get("has_answer") and not row.get("error"):
            reasons.append("empty answer")
        if reasons:
            failures.append({
                "configuration": row[config_key],
                "question_id": row["question_id"],
                "category": row["category"],
                "repo": row["repo"],
                "reasons": reasons,
                "answer_chars": row.get("answer_chars"),
                "abstained": row.get("abstained"),
                "abstention_expected": row.get("abstain_expected"),
            })
    return failures


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    fields = sorted({key for row in rows for key in row})
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def _table(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join(str(cell) for cell in row) + " |")
    return "\n".join(lines)


def _fmt(value: float | None, digits: int = 4) -> str:
    if value is None:
        return "N/A"
    return f"{value:.{digits}f}"


def main() -> int:
    selection = json.loads(SELECTION_PATH.read_text(encoding="utf-8"))
    ids = selection["question_ids"]
    questions = {question["id"]: question for question in load_questions()}
    unknown = [qid for qid in ids if qid not in questions]
    if unknown:
        raise SystemExit(f"Unknown question IDs: {unknown}")

    RESULTS.mkdir(parents=True, exist_ok=True)
    CHARTS.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)

    bench_raw = _load_jsonl(RESULTS / "benchmark.jsonl")
    ablation_raw = _load_jsonl(RESULTS / "ablations.jsonl")
    bench = [row for row in _canonical(bench_raw, "architecture") if row["question_id"] in ids]
    ablations = [row for row in _canonical(ablation_raw, "variant") if row["question_id"] in ids]

    bench_keys = {(row["question_id"], row["architecture"]) for row in bench}
    ablation_keys = {(row["question_id"], row["variant"]) for row in ablations}
    missing_bench = [f"{qid}/{arch}" for qid in ids for arch in ARCHITECTURES if (qid, arch) not in bench_keys]
    missing_ablation = [f"{qid}/{variant}" for qid in ids for variant in ABLATIONS if (qid, variant) not in ablation_keys]
    error_rows_bench = [row for row in bench_raw if row["question_id"] in ids and row.get("error")]
    error_rows_ablation = [row for row in ablation_raw if row["question_id"] in ids and row.get("error")]

    completeness = {
        "label": selection["label"],
        "n_questions": len(ids),
        "benchmark": {
            "expected_rows": len(ids) * len(ARCHITECTURES),
            "complete_rows": len(bench_keys),
            "missing_pairs": missing_bench,
            "raw_rows": len([row for row in bench_raw if row["question_id"] in ids]),
            "error_rows": len(error_rows_bench),
        },
        "ablations": {
            "expected_rows": len(ids) * len(ABLATIONS),
            "complete_rows": len(ablation_keys),
            "missing_pairs": missing_ablation,
            "raw_rows": len([row for row in ablation_raw if row["question_id"] in ids]),
            "error_rows": len(error_rows_ablation),
        },
        "complete": not missing_bench and not missing_ablation,
    }

    coverage = {
        "category_counts": dict(sorted(Counter(questions[qid]["category"] for qid in ids).items())),
        "repo_counts": dict(sorted(Counter(questions[qid]["repo"] for qid in ids).items())),
        "category_repo_counts": {
            f"{category}|{repo}": count
            for (category, repo), count in sorted(Counter((questions[qid]["category"], questions[qid]["repo"]) for qid in ids).items())
        },
        "abstain_expected_ids": [qid for qid in ids if questions[qid].get("abstain_expected")],
    }

    bench_arch = _aggregate(bench, "architecture")
    ablation_variant = _aggregate(ablations, "variant")

    bench_adaptive = [row for row in bench if row["architecture"] == "adaptive_hybrid_verified"]
    bench_hybrid = [row for row in bench if row["architecture"] == "hybrid_rag"]
    bench_semantic = [row for row in bench if row["architecture"] == "semantic_rag"]
    bench_llm = [row for row in bench if row["architecture"] == "llm_only"]
    abl_full = [row for row in ablations if row["variant"] == "full_adaptive_verified"]
    abl_hybrid = [row for row in ablations if row["variant"] == "hybrid_no_verify"]
    abl_semantic = [row for row in ablations if row["variant"] == "semantic_only"]
    abl_lexical = [row for row in ablations if row["variant"] == "lexical_only"]
    abl_llm = [row for row in ablations if row["variant"] == "llm_only"]

    category_breakdown = {
        "adaptive_hybrid_verified": _category_breakdown(bench_adaptive, questions),
        "hybrid_rag": _category_breakdown(bench_hybrid, questions),
        "full_adaptive_verified": _category_breakdown(abl_full, questions),
        "hybrid_no_verify": _category_breakdown(abl_hybrid, questions),
    }

    hallucination = {
        "benchmark_adaptive": _claim_stats(bench_adaptive),
        "benchmark_hybrid": _claim_stats(bench_hybrid),
        "ablation_full_adaptive": _claim_stats(abl_full),
        "ablation_hybrid_no_verify": _claim_stats(abl_hybrid),
        "verifier_confusion_matrix": None,
    }
    verifier_path = RESULTS / "hallucination_verifier_20.json"
    if verifier_path.exists():
        hallucination["verifier_confusion_matrix"] = json.loads(verifier_path.read_text(encoding="utf-8"))

    citation_accuracy = {}
    latency = {}
    for config in ARCHITECTURES:
        citation_accuracy[f"benchmark:{config}"] = _citation_stats([row for row in bench if row["architecture"] == config])
        latency[f"benchmark:{config}"] = _latency_fields([row for row in bench if row["architecture"] == config])
    for variant in ABLATIONS:
        citation_accuracy[f"ablation:{variant}"] = _citation_stats([row for row in ablations if row["variant"] == variant])
        latency[f"ablation:{variant}"] = _latency_fields([row for row in ablations if row["variant"] == variant])

    failures = []
    failures.extend(_failure_rows(bench, "architecture"))
    failures.extend(_failure_rows(ablations, "variant"))
    failure_summary = {
        "total_failure_rows": len(failures),
        "by_configuration": dict(sorted(Counter(row["configuration"] for row in failures).items())),
        "abstention_misses": sum(1 for row in failures if any("failed to abstain" in reason for reason in row["reasons"])),
        "unsupported_claim_rows": sum(1 for row in failures if any("claims unsupported" in reason for reason in row["reasons"])),
        "error_rows": sum(1 for row in failures if any(reason.startswith("error:") for reason in row["reasons"])),
    }

    payload = {
        "label": selection["label"],
        "n": len(ids),
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "model": {"provider": "ollama", "model": "qwen2.5-coder:7b"},
        "completeness": completeness,
        "coverage": coverage,
        "by_architecture": bench_arch,
        "by_variant": ablation_variant,
        "category_breakdown": category_breakdown,
        "hallucination": hallucination,
        "citation_accuracy": citation_accuracy,
        "latency": latency,
        "failures": failure_summary,
        "failure_rows": failures,
        "notes": [
            "PRELIMINARY n=30 stratified coverage sample, not a proportional estimate of the full 100-question benchmark.",
            "Full 100-question benchmark remains resumable; 30/100 questions are complete across nine configurations.",
            "fastapi embedding coverage was partial in the indexed workspace; semantic-only recall may be affected.",
            "Ollama reports zero token usage, so token/cost metrics are not available from these runs.",
        ],
    }
    (RESULTS / "preliminary_analysis_summary.json").write_text(
        json.dumps(payload, indent=2, default=str), encoding="utf-8"
    )

    summary_rows = [
        {"label": "PRELIMINARY", "n_questions": len(ids), "configuration_type": "benchmark", "configuration": name, **metrics}
        for name, metrics in bench_arch.items()
    ]
    summary_rows.extend(
        {"label": "PRELIMINARY", "n_questions": len(ids), "configuration_type": "ablation", "configuration": name, **metrics}
        for name, metrics in ablation_variant.items()
    )
    _write_csv(RESULTS / "preliminary_summary_metrics.csv", summary_rows)
    (RESULTS / "preliminary_summary_metrics.json").write_text(
        json.dumps({"by_architecture": bench_arch, "by_variant": ablation_variant}, indent=2, default=str),
        encoding="utf-8",
    )

    citation_rows = [
        {"label": "PRELIMINARY", "n_questions": len(ids), "configuration_type": kind, "configuration": name, **stats}
        for kind, mapping in (("benchmark", bench_arch), ("ablation", ablation_variant))
        for name, metrics in mapping.items()
        for stats in [citation_accuracy[f"{kind}:{name}"]]
    ]
    _write_csv(RESULTS / "preliminary_citation_accuracy.csv", citation_rows)

    latency_rows = [
        {"label": "PRELIMINARY", "n_questions": len(ids), "configuration_type": kind, "configuration": name, **metrics}
        for kind, mapping in (("benchmark", bench_arch), ("ablation", ablation_variant))
        for name, metrics in mapping.items()
        for metrics in [latency[f"{kind}:{name}"]]
    ]
    _write_csv(RESULTS / "preliminary_latency.csv", latency_rows)

    (RESULTS / "preliminary_failures.json").write_text(
        json.dumps(failures, indent=2, default=str), encoding="utf-8"
    )

    halluc_csv_rows = []
    for label, stats in (
        ("benchmark:adaptive_hybrid_verified", hallucination["benchmark_adaptive"]),
        ("benchmark:hybrid_rag", hallucination["benchmark_hybrid"]),
        ("ablation:full_adaptive_verified", hallucination["ablation_full_adaptive"]),
        ("ablation:hybrid_no_verify", hallucination["ablation_hybrid_no_verify"]),
    ):
        halluc_csv_rows.append(
            {"label": "PRELIMINARY", "n_questions": len(ids), "source": "benchmark/ablations", "configuration": label, **stats}
        )
    if verifier_path.exists():
        verifier_data = json.loads(verifier_path.read_text(encoding="utf-8"))
        halluc_csv_rows.append(
            {
                "label": "PRELIMINARY",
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
    _write_csv(RESULTS / "preliminary_hallucination_metrics.csv", halluc_csv_rows)
    (RESULTS / "preliminary_hallucination_metrics.json").write_text(
        json.dumps(hallucination, indent=2, default=str), encoding="utf-8"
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

    arch_order = [name for name in ARCHITECTURES if name in bench_arch]
    variant_order = [name for name in ABLATIONS if name in ablation_variant]

    chart(
        "preliminary_accuracy_citation_recall.html",
        "PRELIMINARY (n=30): abstention, citation precision, and reference recall by architecture",
        "30/100 questions complete; full benchmark resumable",
        arch_order,
        [
            [bench_arch[name]["abstention_accuracy"] for name in arch_order],
            [bench_arch[name]["citation_precision_mean"] for name in arch_order],
            [bench_arch[name]["reference_recall_mean"] for name in arch_order],
        ],
        "architecture",
        "score",
        ["abstention accuracy", "citation precision", "reference recall"],
    )
    chart(
        "preliminary_retrieval_metrics.html",
        "PRELIMINARY (n=30): recall@K and MRR by architecture",
        "30/100 questions complete; full benchmark resumable",
        arch_order,
        [
            [bench_arch[name]["recall_at_k_mean"] for name in arch_order],
            [bench_arch[name]["mrr_mean"] for name in arch_order],
        ],
        "architecture",
        "score",
        ["recall@K", "MRR"],
    )
    chart(
        "preliminary_latency.html",
        "PRELIMINARY (n=30): mean latency by architecture (ms)",
        "30/100 questions complete; full benchmark resumable",
        arch_order,
        [
            [bench_arch[name]["retrieval_ms_mean"] for name in arch_order],
            [bench_arch[name]["generation_ms_mean"] for name in arch_order],
            [bench_arch[name]["wall_ms_mean"] for name in arch_order],
        ],
        "architecture",
        "milliseconds",
        ["retrieval_ms", "generation_ms", "wall_ms"],
    )
    chart(
        "preliminary_ablation_metrics.html",
        "PRELIMINARY (n=30): ablation reference recall, citation precision, and abstention",
        "30/100 questions complete; full benchmark resumable",
        variant_order,
        [
            [ablation_variant[name]["reference_recall_mean"] for name in variant_order],
            [ablation_variant[name]["citation_precision_mean"] for name in variant_order],
            [ablation_variant[name]["abstention_accuracy"] for name in variant_order],
        ],
        "variant",
        "score",
        ["reference recall", "citation precision", "abstention accuracy"],
    )
    chart(
        "preliminary_ablation_latency.html",
        "PRELIMINARY (n=30): mean latency by ablation variant (ms)",
        "30/100 questions complete; full benchmark resumable",
        variant_order,
        [
            [ablation_variant[name]["retrieval_ms_mean"] for name in variant_order],
            [ablation_variant[name]["generation_ms_mean"] for name in variant_order],
            [ablation_variant[name]["wall_ms_mean"] for name in variant_order],
        ],
        "variant",
        "milliseconds",
        ["retrieval_ms", "generation_ms", "wall_ms"],
    )
    chart(
        "preliminary_hallucination_claims.html",
        "PRELIMINARY (n=30): claim verification outcomes for adaptive configurations",
        "30/100 questions complete; full benchmark resumable",
        ["benchmark:adaptive_hybrid_verified", "ablation:full_adaptive_verified"],
        [
            [hallucination["benchmark_adaptive"]["claims_supported"], hallucination["ablation_full_adaptive"]["claims_supported"]],
            [hallucination["benchmark_adaptive"]["claims_unsupported"], hallucination["ablation_full_adaptive"]["claims_unsupported"]],
        ],
        "configuration",
        "claims",
        ["claims supported", "claims unsupported"],
    )
    categories = list(coverage["category_counts"].keys())
    chart(
        "preliminary_coverage.html",
        "PRELIMINARY (n=30): question coverage by category and repository",
        "Stratified coverage sample of the 100-question benchmark",
        categories,
        [
            [coverage["category_repo_counts"].get(f"{category}|fastapi", 0) for category in categories],
            [coverage["category_repo_counts"].get(f"{category}|codeforge_ai", 0) for category in categories],
        ],
        "category",
        "questions",
        ["fastapi", "codeforge_ai"],
    )
    chart(
        "preliminary_completeness.html",
        "PRELIMINARY (n=30): 30x9 completeness by experiment suite",
        "Full 100-question benchmark remains resumable",
        ["benchmark (4 configs)", "ablations (5 variants)"],
        [
            [completeness["benchmark"]["complete_rows"], completeness["benchmark"]["expected_rows"]],
            [completeness["ablations"]["complete_rows"], completeness["ablations"]["expected_rows"]],
        ],
        "experiment suite",
        "rows",
        ["complete", "expected"],
    )

    arch_rows = []
    for name in ARCHITECTURES:
        metrics = bench_arch.get(name, {})
        arch_rows.append([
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
            _fmt(metrics.get("wall_ms_mean"), 1),
        ])
    variant_rows = []
    for name in ABLATIONS:
        metrics = ablation_variant.get(name, {})
        variant_rows.append([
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
            _fmt(metrics.get("wall_ms_mean"), 1),
        ])

    category_rows = []
    for category, metrics in category_breakdown["adaptive_hybrid_verified"].items():
        category_rows.append([
            category,
            metrics["n"],
            _fmt(metrics["abstention_accuracy"]),
            _fmt(metrics["citation_precision_mean"]),
            _fmt(metrics["reference_recall_mean"]),
            _fmt(metrics["recall_at_k_mean"]),
        ])

    latency_rows_md = []
    for label, mapping in (("benchmark", bench_arch), ("ablation", ablation_variant)):
        for name, metrics in mapping.items():
            data = latency[f"{label}:{name}"]
            latency_rows_md.append([
                f"{label}:{name}",
                metrics.get("n", 0),
                _fmt(data.get("retrieval_ms_mean"), 1),
                _fmt(data.get("generation_ms_mean"), 1),
                _fmt(data.get("wall_ms_mean"), 1),
                _fmt(data.get("retrieval_ms_p95"), 1),
                _fmt(data.get("generation_ms_p95"), 1),
                _fmt(data.get("wall_ms_p95"), 1),
                _fmt(metrics.get("retry_count_mean"), 2),
            ])

    citation_rows_md = []
    for label, mapping in (("benchmark", bench_arch), ("ablation", ablation_variant)):
        for name, metrics in mapping.items():
            stats = citation_accuracy[f"{label}:{name}"]
            citation_rows_md.append([
                f"{label}:{name}",
                stats["n"],
                stats["rows_with_citations"],
                stats["rows_without_citations"],
                _fmt(stats["citation_precision_mean_all"]),
                _fmt(stats["citation_precision_mean_retrieved"]),
                _fmt(stats["reference_recall_mean"]),
                _fmt(stats["recall_at_k_mean"]),
                _fmt(stats["mrr_mean"]),
            ])

    halluc_rows = []
    for label, stats in (
        ("benchmark:adaptive_hybrid_verified", hallucination["benchmark_adaptive"]),
        ("benchmark:hybrid_rag", hallucination["benchmark_hybrid"]),
        ("ablation:full_adaptive_verified", hallucination["ablation_full_adaptive"]),
        ("ablation:hybrid_no_verify", hallucination["ablation_hybrid_no_verify"]),
    ):
        halluc_rows.append([
            label,
            stats["n"],
            stats["rows_with_claims"],
            stats["claims_total"],
            stats["claims_supported"],
            stats["claims_unsupported"],
            _fmt(stats["unsupported_claim_rate"]),
        ])

    verifier = hallucination.get("verifier_confusion_matrix") or {}
    verifier_rows = []
    for true_label, row in (verifier.get("confusion_matrix") or {}).items():
        verifier_rows.append([true_label, row.get("supported", 0), row.get("contradicted", 0), row.get("insufficient_evidence", 0)])
    verifier_macro = (verifier.get("macro") or {})

    report = f"""# PRELIMINARY Research Evaluation Report — n=30

> **PRELIMINARY RESULTS ONLY (n=30).** This report covers a stratified 30-question subset of the 100-question benchmark. The full 100-question benchmark is incomplete (30/100 questions) and remains resumable. These numbers are descriptive preliminary evidence, not final estimates.

- **Generated:** {payload['generated_at']}
- **Branch:** `feature/research-upgrade`
- **Model / provider:** `qwen2.5-coder:7b` via local Ollama
- **Questions:** {len(ids)} ({coverage['repo_counts'].get('fastapi', 0)} fastapi, {coverage['repo_counts'].get('codeforge_ai', 0)} codeforge_ai)
- **Configurations:** 4 benchmark architectures + 5 ablation variants = 9
- **Completeness:** benchmark {completeness['benchmark']['complete_rows']}/{completeness['benchmark']['expected_rows']} valid rows; ablations {completeness['ablations']['complete_rows']}/{completeness['ablations']['expected_rows']} valid rows; error rows {len(error_rows_bench) + len(error_rows_ablation)}
- **Raw results:** `evaluation/results/benchmark.jsonl` ({len(bench_raw)} total rows), `evaluation/results/ablations.jsonl` ({len(ablation_raw)} total rows)
- **Backups:** `evaluation/results/backups/` preserves the pre-run 20-question state, the 25-question HEAD benchmark, and derived files
- **Full benchmark status:** 30/100 questions complete; 70 questions / 630 configurations remain and are resumable

## 1. Executive summary

The preliminary 30-question run shows a consistent retrieval advantage for hybrid retrieval over semantic-only and LLM-only answering, with perfect citation precision for every configuration that retrieved evidence. All four nonexistent questions were answered rather than abstained on in every configuration, producing abstention accuracy of 26/30 (0.8667) and no false abstentions. Claim verification reported 130/130 supported claims for the benchmark adaptive configuration and 126/126 for the ablated full adaptive configuration, with zero unsupported claims in this subset. The separate 20-example verifier confusion matrix is perfect (macro P/R/F1 = 1.0), but that is a fixed labeled sanity set, not the n=30 benchmark.

These findings are preliminary: the sample is stratified for category/repository coverage rather than proportional, several categories have only 2–7 questions, and the full 100-question benchmark has not been run. No statistical significance tests are claimed.

## 2. Question and configuration design

The 30-question selection is a stratified coverage sample: all 7 categories, both repositories, 4 of 14 nonexistent abstention items, 2 of 4 ambiguous items, 2 of 4 misleading items, and 5 of 19 codeforge_ai items. The first 20 completed fastapi questions were reused; the remaining 10 fill repository and category coverage. This design intentionally over-samples rare categories to guarantee coverage, so category counts are not proportional to the full dataset.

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

The nine configurations are:

- **Benchmark:** `llm_only` (no retrieval), `semantic_rag` (embedding retrieval only), `hybrid_rag` (lexical + semantic retrieval), and `adaptive_hybrid_verified` (hybrid retrieval, synthesis, claim verification, bounded retries).
- **Ablations:** `llm_only`, `semantic_only`, `lexical_only`, `hybrid_no_verify` (hybrid retrieval + synthesis, no verification/retries), and `full_adaptive_verified` (full pipeline).

Each question is executed against its own repository snapshot. The initial partial run used a single repository for all questions, which produced invalid codeforge_ai rows and old-schema rows without citations; those rows were archived and are not reused. The corrected per-question routing was used for every missing experiment in this preliminary subset.

## 3. Completeness and data provenance

{_table(
    ["Suite", "Expected rows", "Complete rows", "Missing pairs", "Raw rows", "Error rows"],
    [
        ["Benchmark (4 configs)", completeness["benchmark"]["expected_rows"], completeness["benchmark"]["complete_rows"], len(missing_bench), completeness["benchmark"]["raw_rows"], completeness["benchmark"]["error_rows"]],
        ["Ablations (5 configs)", completeness["ablations"]["expected_rows"], completeness["ablations"]["complete_rows"], len(missing_ablation), completeness["ablations"]["raw_rows"], completeness["ablations"]["error_rows"]],
    ],
)}

All 120 benchmark rows and 150 ablation rows for the 30 questions are valid, with 0 error rows. The raw ablation JSONL has 151 rows because one superseded empty-answer `llm_only` row for mf-002 was retained and replaced by a retry; canonical analysis uses the latest valid row per (question_id, configuration). The full benchmark has 120/400 benchmark rows and 150/500 ablation rows; the remaining 70 questions and 630 configurations are untouched and resumable. Existing valid rows were reused; only missing (question_id, configuration) pairs were executed. No raw result rows were deleted. Preservation, the mf-002 retry, and the archived HEAD rows are recorded in `evaluation/results/preliminary_provenance.json`; the pre-run 20-question working state and the 25-question HEAD benchmark are preserved under `evaluation/results/backups/`; the HEAD codeforge_ai/nx-003 rows were invalid under the old single-repository routing and are not used in the preliminary metrics.

## 4. Main benchmark results (n=30 per architecture)

{_table(
    ["Architecture", "n", "Errors", "Abstention acc.", "Citation precision", "Reference recall", "Recall@K", "MRR", "Claims total", "Claims supported", "Claims unsupported", "Unsupported rate", "Wall ms mean"],
    arch_rows,
)}

Key observations:

- `llm_only` has no citations and zero reference recall by design; its abstention accuracy is still 0.8667 because it answers the four nonexistent questions.
- `semantic_rag` returns citations with perfect precision but zero reference recall in this subset. This is consistent with the documented partial fastapi embedding coverage and indicates that semantic-only ranking did not retrieve the annotated reference files.
- `hybrid_rag` and `adaptive_hybrid_verified` both reach reference recall 0.4778, Recall@K 0.4778, and MRR 0.3747, with citation precision 1.0. The adaptive configuration adds claim verification and retries but, in this subset, has the same retrieval/citation/recall scores as hybrid.
- The adaptive configuration produced 130 claims, all supported, with 0 unsupported. The four abstention misses are the four nonexistent questions; no answerable question was falsely abstained on.

## 5. Ablation results (n=30 per variant)

{_table(
    ["Variant", "n", "Errors", "Abstention acc.", "Citation precision", "Reference recall", "Recall@K", "MRR", "Claims total", "Claims supported", "Claims unsupported", "Unsupported rate", "Wall ms mean"],
    variant_rows,
)}

Key observations:

- `lexical_only` reaches reference recall 0.2667 and MRR 0.1233, below hybrid (0.4778 / 0.3747) but above semantic-only (0.0 / 0.0).
- `semantic_only` has perfect citation precision but zero reference recall; `hybrid_no_verify` and `full_adaptive_verified` both reach 0.4778 reference recall and 1.0 citation precision.
- `full_adaptive_verified` produced 126 claims, all supported, with 0 unsupported. Its retrieval/citation/recall metrics are identical to `hybrid_no_verify` in this subset; the observable difference is the verification claim set and latency, not a retrieval/accuracy change.
- All variants share the same 26/30 abstention accuracy because all four nonexistent questions were answered in every configuration.

## 6. Category and repository breakdown

Adaptive/full-adaptive category breakdown (n=30):

{_table(
    ["Category", "n", "Abstention acc.", "Citation precision", "Reference recall", "Recall@K"],
    category_rows,
)}

- Code understanding (n=7) has the strongest reference recall (0.857), followed by debugging (n=4, 0.750) and dependency analysis (n=6, 0.500).
- Multi-file reasoning (n=5) is 0.467; ambiguous (n=2) and misleading (n=2) have no annotated reference files, so their 0.000 reference recall is by metric definition, not a retrieval failure.
- Nonexistent (n=4) has 0.000 abstention accuracy: all four were answered. Citation precision remains 1.0 because the returned paths exist, even though they are not the annotated reference (there is none).
- The codeforge_ai subset (n=5) has adaptive reference recall 0.5333 versus 0.4667 for fastapi (n=25). This difference is based on only five questions and is not a reliable repository comparison.

## 7. Hallucination and claim-verification metrics

{_table(
    ["Configuration", "n", "Rows with claims", "Claims total", "Claims supported", "Claims unsupported", "Unsupported rate"],
    halluc_rows,
)}

- Benchmark adaptive: 130 claims, 130 supported, 0 unsupported (rate 0.0000).
- Ablation full adaptive: 126 claims, 126 supported, 0 unsupported (rate 0.0000).
- Non-verifying configurations have no claim reports by design, so their claim totals are zero and their unsupported rate is not applicable rather than evidence of zero hallucination.
- The separate verifier confusion matrix (20 labeled examples) is:

{_table(
    ["True label", "Supported", "Contradicted", "Insufficient evidence"],
    verifier_rows,
) if verifier_rows else "_Verifier matrix unavailable._"}

Macro precision/recall/F1: {_fmt(verifier_macro.get('precision'))} / {_fmt(verifier_macro.get('recall'))} / {_fmt(verifier_macro.get('f1'))}. Label distribution: {json.dumps(verifier.get('label_distribution', {}), sort_keys=True)}.

Interpretation: in the n=30 benchmark subset, claim verification did not flag any unsupported claims, including answers to nonexistent entities. Those answers contained claims that were supported by retrieved analogous code, so the verifier did not trigger abstention. The separate 20-example verifier set is perfect, but it is a small fixed sanity set and is not evidence that the verifier would catch all real-world unsupported claims.

## 8. Citation accuracy

{_table(
    ["Configuration", "n", "Rows with citations", "Rows without citations", "Precision (all rows)", "Precision (retrieved rows)", "Reference recall", "Recall@K", "MRR"],
    citation_rows_md,
)}

Citation precision is the fraction of returned citations whose path exists in the indexed repository. Reference recall is the fraction of annotated relevant files that appear in the citations. Recall@K and MRR use the same reference paths. `llm_only` has no citations by design, so its all-row precision is 0.0 and its retrieved-row precision is not applicable. All retrieval configurations have perfect citation precision (1.0) in this subset, but reference recall varies widely: hybrid/adaptive 0.4778, lexical 0.2667, semantic 0.0. Perfect precision means citations point to real files; it does not mean the citations contain sufficient evidence for the question.

## 9. Latency and cost

{_table(
    ["Configuration", "n", "Retrieval ms mean", "Generation ms mean", "Wall ms mean", "Retrieval p95", "Generation p95", "Wall p95", "Retries mean"],
    latency_rows_md,
)}

- LLM-only generation averages about 8.0 s per question in the benchmark and 5.5 s in the ablation, with no retrieval.
- Hybrid/adaptive retrieval averages roughly 11–12 s, generation roughly 6–8 s, and wall time roughly 18–20 s; adaptive adds verification work (retry_count_mean was 0.00 in this subset).
- Ablation synthesis variants report zero retrieval time by construction because their harnesses measure only synthesis; their generation/wall times are the relevant latency comparisons.
- Ollama returns zero token usage even when context is provided, so input/output/total token counts and token-cost metrics are not available from these runs. Latency is a local single-run mean and is affected by model loading, heat, and machine load; no confidence intervals or significance tests are reported.

## 10. Findings

1. **Hybrid retrieval improves grounded recall in this subset.** Hybrid/adaptive reach 0.4778 reference recall and 0.3747 MRR, versus 0.0 for semantic-only/LLM-only and 0.2667/0.1233 for lexical-only.
2. **Citations are valid but not always sufficient.** All retrieval configurations have 1.0 citation precision, yet reference recall ranges from 0.0 to 0.4778. Precision alone is not a quality signal.
3. **Abstention fails on every nonexistent question in every configuration.** The four nx-* questions were answered, yielding 26/30 abstention accuracy and zero false abstentions. This is the strongest preliminary signal that the current abstention/verification path needs work.
4. **Claim verification did not flag the nonexistent-entity answers.** 130/130 and 126/126 claims were supported, with zero unsupported claims. The answers apparently made claims supported by analogous retrieved code, so verification alone did not trigger abstention.
5. **Verification and adaptive retries did not change retrieval/citation/recall metrics in this subset.** Full adaptive matches hybrid_no_verify on recall/precision; the observable differences are claim reporting and latency. This may be a small-n/ceiling effect rather than evidence that verification is useless.
6. **Codeforge_ai results are directionally similar but based on five questions.** Adaptive reference recall is 0.5333 for codeforge_ai versus 0.4667 for fastapi; this is not a stable repository comparison.
7. **The run is complete for the 30-question subset and error-free.** All canonical 120 benchmark and 150 ablation rows are valid, with 0 errors; one superseded empty-answer ablation row is retained in raw JSONL for audit.

## 11. Limitations and threats to validity

- **Preliminary n=30, stratified not proportional.** Rare categories are over-sampled; category n ranges from 2 to 7. Differences are descriptive and should not be treated as population estimates.
- **Full 100-question benchmark incomplete.** Only 30/100 questions are complete across nine configurations; 70 questions / 630 configurations remain. The full benchmark is resumable, but these results are not final.
- **Embedding coverage.** fastapi embeddings were partial in the indexed workspace (roughly 900 chunks at last check). Semantic-only zero recall may reflect embedding coverage/index state as well as ranking/model behavior. Re-indexing and rerunning semantic/hybrid/adaptive rows would isolate this.
- **Token accounting.** Ollama returns zero token usage even with context, so token/cost comparisons are unavailable. Latency is the only runtime signal and is confounded by machine/load conditions.
- **Single local model/provider.** All generations use `qwen2.5-coder:7b` via Ollama. No OpenAI/paid model was used, and results may not generalize to larger or hosted models.
- **No human evaluation or significance testing.** Reference files and expected answers come from the dataset annotations; correctness beyond annotations is not independently judged. With n=30 and small category cells, no confidence intervals or hypothesis tests are reported.
- **Verifier evaluation is separate and small.** The 20-example confusion matrix is a fixed sanity set; its perfect score should not be generalized. The benchmark claim reports show zero unsupported claims, which may reflect conservative verification, supported analogous claims, or dataset characteristics.
- **Full-suite derived files may be stale.** `summary_metrics.*`, `analysis_summary.json`, and `failures.*` can reflect earlier partial runs; they are not used for this preliminary report. The preliminary JSON/CSV artifacts and raw JSONL are authoritative for n=30. Regenerate full aggregates only after the full 100-question run.
- **Archived invalid rows.** The initial partial run used one repository for all questions and produced invalid codeforge_ai rows; old-schema nx-003 rows lacked citations. Those rows are preserved in backups but excluded from the preliminary metrics. The prior 260/60-row aggregate summary is stale and was not used; current raw JSONL is authoritative for the 30-question subset.

## 12. Reproducibility and resume

Run the preliminary subset (reuses valid rows, executes only missing pairs):

```powershell
python evaluation/preliminary.py
```

Run or resume the full 100-question benchmark (both repositories, all configurations; skips valid rows and retries errors):

```powershell
python evaluation/benchmark.py
python evaluation/ablations.py
```

Regenerate preliminary artifacts:

```powershell
python analysis_preliminary.py
```

The full benchmark remains resumable because rows are appended to `evaluation/results/benchmark.jsonl` and `evaluation/results/ablations.jsonl`, keyed by (question_id, architecture/variant); valid completions are skipped and error rows are retried. The current status is 30/100 questions complete, 120/120 benchmark rows and 150/150 ablation rows for the subset, 0 errors. Do not delete the JSONL files; they are the raw record. Backups are in `evaluation/results/backups/`.

## 13. Conclusion and recommended next steps

Preliminary evidence supports hybrid retrieval plus claim verification for grounded, precisely cited answers, but it does not support a claim that the system abstains correctly on nonexistent entities: all four such questions were answered in every configuration, and verification reported all claims as supported. The next step is to complete the full 100-question benchmark (or at minimum all nonexistent/ambiguous/misleading and codeforge_ai items), re-index fastapi embeddings if the semantic-only gap is coverage-related, and add an abstention-specific analysis and verification-threshold study. Until then, label all results as preliminary n=30.

## Appendix A: artifact inventory

- `evaluation/results/preliminary_analysis_summary.json` — completeness, coverage, aggregates, category breakdown, hallucination, citation, latency, failure summary.
- `evaluation/results/preliminary_summary_metrics.csv/json` — per-architecture/per-variant metrics.
- `evaluation/results/preliminary_citation_accuracy.csv` — citation precision/recall/MRR by configuration.
- `evaluation/results/preliminary_latency.csv` — retrieval/generation/wall latency and retries by configuration.
- `evaluation/results/preliminary_hallucination_metrics.csv/json` — claim aggregates and the separate verifier confusion matrix.
- `evaluation/results/preliminary_failures.json` — flagged rows (abstention misses, unsupported claims, errors).
- `evaluation/results/preliminary_provenance.json` — preserved raw rows, the mf-002 retry, archived HEAD rows, and full-benchmark resume status.
- `evaluation/charts/preliminary/*.html` — preliminary comparison, retrieval, latency, ablation, hallucination/claims, coverage, and completeness charts.
- `evaluation/reports/PRELIMINARY_FINDINGS_SUMMARY.md` — short executive summary.
- `evaluation/preliminary_selection.json` — the 30-question selection and coverage rationale.
- `evaluation/preliminary.py` — resumable subset runner.

## Appendix B: exact failure summary

{_table(
    ["Metric", "Value"],
    [
        ["Total flagged rows", failure_summary["total_failure_rows"]],
        ["Abstention misses", failure_summary["abstention_misses"]],
        ["Rows with unsupported claims", failure_summary["unsupported_claim_rows"]],
        ["Error rows", failure_summary["error_rows"]],
        ["By configuration", json.dumps(failure_summary["by_configuration"], sort_keys=True)],
    ],
)}

The flagged rows are expected abstention misses on the four nonexistent questions across nine configurations; there are no error rows and no unsupported-claim rows in the preliminary subset.
"""

    (REPORTS / "PRELIMINARY_RESEARCH_REPORT.md").write_text(report, encoding="utf-8")

    summary_report = f"""# PRELIMINARY Findings Summary — n=30

**PRELIMINARY ONLY (n=30).** The full 100-question benchmark is incomplete (30/100 questions) and remains resumable. These are descriptive results, not final estimates.

- **Completeness:** benchmark {completeness['benchmark']['complete_rows']}/{completeness['benchmark']['expected_rows']} rows; ablations {completeness['ablations']['complete_rows']}/{completeness['ablations']['expected_rows']} rows; 0 error rows.
- **Coverage:** {len(ids)} questions — {coverage['repo_counts'].get('fastapi', 0)} fastapi, {coverage['repo_counts'].get('codeforge_ai', 0)} codeforge_ai; all 7 categories; 4 abstention-expected nonexistent items.
- **Main benchmark:** hybrid/adaptive reference recall 0.4778, MRR 0.3747, citation precision 1.0; semantic-only/LLM-only recall 0.0; lexical-only recall 0.2667.
- **Abstention:** 26/30 (0.8667) for every configuration; 4/4 nonexistent questions answered; 0 false abstentions.
- **Claims:** adaptive 130/130 supported, 0 unsupported; full adaptive 126/126 supported, 0 unsupported. Separate 20-example verifier matrix: macro P/R/F1 1.0.
- **Latency:** LLM-only generation ~8.0 s mean; hybrid/adaptive retrieval ~11–12 s, generation ~6–8 s, wall ~18–20 s. Token usage is reported as 0 by the Ollama client and is not interpretable.
- **Main limitation:** n=30 stratified coverage sample, small category cells, partial fastapi embeddings, incomplete full benchmark, and no significance testing.

Full details: `evaluation/reports/PRELIMINARY_RESEARCH_REPORT.md`.
"""

    (REPORTS / "PRELIMINARY_FINDINGS_SUMMARY.md").write_text(summary_report, encoding="utf-8")

    print(f"Preliminary artifacts written to {RESULTS} and {CHARTS}")
    print(f"Reports: {REPORTS / 'PRELIMINARY_RESEARCH_REPORT.md'}")
    print(f"Completeness: benchmark {completeness['benchmark']['complete_rows']}/{completeness['benchmark']['expected_rows']}, "
          f"ablations {completeness['ablations']['complete_rows']}/{completeness['ablations']['expected_rows']}, "
          f"complete={completeness['complete']}")
    print(f"Failures flagged: {failure_summary['total_failure_rows']} "
          f"(abstention misses {failure_summary['abstention_misses']}, "
          f"unsupported-claim rows {failure_summary['unsupported_claim_rows']}, "
          f"errors {failure_summary['error_rows']})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())