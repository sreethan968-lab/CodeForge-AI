"""Phase 6.3 paired statistical validation.

Compares comparable Phase 6.2 architectures with a paired bootstrap that
resamples question IDs (not rows), separately for development and held-out.
Metrics and suites are paired by question_id. Unsupported-claim rates are
reported only where both configurations ran claim verification.

No benchmark is rerun. This reads the committed 900 Phase 6.2 rows.
"""

from __future__ import annotations

import json
import random
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))


ITERATIONS = 2000
SEED = 20261220
CONFIDENCE = 0.95


PAIRS = [
    {
        "id": "adaptive_vs_hybrid",
        "description": "adaptive_hybrid_verified vs hybrid_rag",
        "a": ("benchmark", "adaptive_hybrid_verified"),
        "b": ("benchmark", "hybrid_rag"),
    },
    {
        "id": "full_adaptive_vs_adaptive",
        "description": "full_adaptive_verified vs adaptive_hybrid_verified",
        "a": ("ablations", "full_adaptive_verified"),
        "b": ("benchmark", "adaptive_hybrid_verified"),
    },
    {
        "id": "hybrid_no_verify_vs_hybrid",
        "description": "hybrid_no_verify vs hybrid_rag",
        "a": ("ablations", "hybrid_no_verify"),
        "b": ("benchmark", "hybrid_rag"),
    },
    {
        "id": "semantic_only_vs_semantic_rag",
        "description": "semantic_only vs semantic_rag",
        "a": ("ablations", "semantic_only"),
        "b": ("benchmark", "semantic_rag"),
    },
    {
        "id": "lexical_only_vs_hybrid",
        "description": "lexical_only vs hybrid_rag",
        "a": ("ablations", "lexical_only"),
        "b": ("benchmark", "hybrid_rag"),
    },
    {
        "id": "llm_only_vs_hybrid",
        "description": "benchmark/llm_only vs hybrid_rag",
        "a": ("benchmark", "llm_only"),
        "b": ("benchmark", "hybrid_rag"),
    },
]


METRICS = [
    ("reference_recall", True),
    ("recall_at_k", True),
    ("mrr", True),
    ("citation_precision", True),
    ("abstention_correct", True),
    ("wall_ms", False),
    ("retrieval_ms", False),
    ("generation_ms", False),
    ("retry_count", False),
    ("unsupported_claim_rate", False),
]


def value(row: dict[str, Any], metric: str) -> float | None:
    if metric == "abstention_correct":
        raw = row.get("abstention_correct")
        return None if raw is None else float(raw)
    raw = row.get(metric)
    return None if raw is None else float(raw)


def percentile(values: list[float], q: float) -> float:
    if not values:
        return float("nan")
    ordered = sorted(values)
    position = (len(ordered) - 1) * q
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def main() -> int:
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

    index: dict[tuple[str, str, str], dict[str, dict[str, Any]]] = defaultdict(lambda: defaultdict(dict))
    for row in rows:
        index[row["_suite"]][row["architecture"]][row["question_id"]] = row

    rng = random.Random(SEED)
    results: list[dict[str, Any]] = []
    for pair in PAIRS:
        for split in ("development", "held_out"):
            for metric, higher_is_better in METRICS:
                if metric == "unsupported_claim_rate" and pair["id"] != "full_adaptive_vs_adaptive":
                    continue
                a_suite, a_config = pair["a"]
                b_suite, b_config = pair["b"]
                a_rows = index[a_suite][a_config]
                b_rows = index[b_suite][b_config]
                paired: list[tuple[float, float]] = []
                for question_id in sorted(set(a_rows) & set(b_rows)):
                    a_row = a_rows[question_id]
                    b_row = b_rows[question_id]
                    if a_row.get("split") != split or b_row.get("split") != split:
                        continue
                    if metric == "unsupported_claim_rate":
                        if (a_row.get("claims_total") or 0) <= 0 or (b_row.get("claims_total") or 0) <= 0:
                            continue
                    a_value = value(a_row, metric)
                    b_value = value(b_row, metric)
                    if a_value is None or b_value is None:
                        continue
                    paired.append((a_value, b_value))
                n = len(paired)
                if n == 0:
                    continue
                raw_difference = sum(b - a for a, b in paired) / n
                if higher_is_better:
                    benefits = [b - a for a, b in paired]
                else:
                    benefits = [a - b for a, b in paired]
                mean_benefit = sum(benefits) / n
                boot: list[float] = []
                for _ in range(ITERATIONS):
                    sample = [paired[rng.randrange(n)] for _ in range(n)]
                    if higher_is_better:
                        boot.append(sum(b - a for a, b in sample) / n)
                    else:
                        boot.append(sum(a - b for a, b in sample) / n)
                alpha = (1.0 - CONFIDENCE) / 2.0
                ci_low = percentile(boot, alpha)
                ci_high = percentile(boot, 1.0 - alpha)
                if ci_low > 0:
                    classification = "improvement"
                elif ci_high < 0:
                    classification = "degradation"
                else:
                    classification = "inconclusive"
                if n < 10:
                    reliability = "insufficient_pairs"
                elif split == "held_out":
                    reliability = "small_held_out"
                else:
                    reliability = "ok"
                results.append(
                    {
                        "pair_id": pair["id"],
                        "pair_description": pair["description"],
                        "a": {"suite": a_suite, "config": a_config},
                        "b": {"suite": b_suite, "config": b_config},
                        "benefit_orientation": "B - A; higher is better"
                        if higher_is_better
                        else "A - B; lower is better",
                        "split": split,
                        "metric": metric,
                        "higher_is_better": higher_is_better,
                        "resampling_unit": "question_id",
                        "bootstrap_iterations": ITERATIONS,
                        "confidence": CONFIDENCE,
                        "seed": SEED,
                        "paired_questions": n,
                        "mean_a": round(sum(a for a, _ in paired) / n, 6),
                        "mean_b": round(sum(b for _, b in paired) / n, 6),
                        "raw_difference_b_minus_a": round(raw_difference, 6),
                        "mean_benefit_positive_b_better": round(mean_benefit, 6),
                        "ci_low": round(ci_low, 6),
                        "ci_high": round(ci_high, 6),
                        "classification": classification,
                        "reliability": reliability,
                    }
                )

    counts = Counter(item["classification"] for item in results)
    improvements = [item for item in results if item["classification"] == "improvement"]
    degradations = [item for item in results if item["classification"] == "degradation"]
    inconclusive = [item for item in results if item["classification"] == "inconclusive"]
    summary = {
        "generated_at": "2026-12-20T00:00:00Z",
        "phase": "phase6.3",
        "source_results": "evaluation/results/phase6.2 (900 committed rows)",
        "benchmarks_rerun": False,
        "resampling_unit": "question_id",
        "bootstrap_iterations": ITERATIONS,
        "seed": SEED,
        "confidence": CONFIDENCE,
        "pairs": [pair["id"] for pair in PAIRS],
        "metrics": [metric for metric, _ in METRICS],
        "results": results,
        "summary": {
            "comparisons": len(results),
            "improvement": counts.get("improvement", 0),
            "degradation": counts.get("degradation", 0),
            "inconclusive": counts.get("inconclusive", 0),
            "insufficient_pairs": sum(1 for item in results if item["reliability"] == "insufficient_pairs"),
            "small_held_out": sum(1 for item in results if item["reliability"] == "small_held_out"),
        },
        "notes": [
            "Unsupported claim rates are paired only for full_adaptive_vs_adaptive, the only pair where both configurations ran claim verification.",
            "abstention_correct is the existing policy metric (correct abstention or correct answer), not ground-truth answer correctness.",
            "Held-out has 20 questions per configuration; CIs are wide and reliability is labeled small_held_out.",
            "No benchmark was rerun; the rows are the committed Phase 6.2 results.",
        ],
    }
    out_dir = REPO_ROOT / "evaluation" / "results" / "phase63"
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "statistical_validation.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )

    lines = [
        "# Phase 6.3 Paired Statistical Validation",
        "",
        f"- Resampling unit: question_id; bootstrap iterations: {ITERATIONS}; seed: {SEED}; confidence: {CONFIDENCE:.0%}.",
        f"- Comparisons: {len(results)}; improvements: {counts.get('improvement', 0)}; degradations: {counts.get('degradation', 0)}; inconclusive: {counts.get('inconclusive', 0)}.",
        "- Benchmarks were not rerun; this uses the committed 900 Phase 6.2 rows.",
        "- Positive benefit means B is better than A. For higher-is-better metrics, benefit = B - A; for lower-is-better metrics (latency, retries, unsupported rate), benefit = A - B.",
        "",
        "## Significant improvements",
        "",
    ]
    if improvements:
        for item in improvements:
            lines.append(
                f"- {item['pair_description']} (A={item['a']['config']}, B={item['b']['config']}) / "
                f"{item['split']} / `{item['metric']}`: B is better than A; benefit "
                f"{item['mean_benefit_positive_b_better']:.6g} "
                f"(95% CI {item['ci_low']:.6g} to {item['ci_high']:.6g}); "
                f"n={item['paired_questions']} ({item['reliability']})."
            )
    else:
        lines.append("- None.")
    lines.extend(["", "## Significant degradations", ""])
    if degradations:
        for item in degradations:
            lines.append(
                f"- {item['pair_description']} (A={item['a']['config']}, B={item['b']['config']}) / "
                f"{item['split']} / `{item['metric']}`: B is worse than A; benefit "
                f"{item['mean_benefit_positive_b_better']:.6g} "
                f"(95% CI {item['ci_low']:.6g} to {item['ci_high']:.6g}); "
                f"n={item['paired_questions']} ({item['reliability']})."
            )
    else:
        lines.append("- None.")
    lines.extend([
        "",
        "## Inconclusive / insufficient",
        "",
        f"- Inconclusive comparisons: {len(inconclusive)}.",
        f"- Insufficient-pair comparisons: {summary['summary']['insufficient_pairs']}.",
        "- The full per-comparison table is in `statistical_validation.json`.",
        "- Held-out comparisons use 20 questions and are labeled small_held_out; their intervals are wide.",
        "- Answer correctness is not measured; `abstention_correct` is the existing policy metric.",
    ])
    (out_dir / "STATISTICAL_VALIDATION.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {out_dir / 'statistical_validation.json'}")
    print(f"wrote {out_dir / 'STATISTICAL_VALIDATION.md'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())