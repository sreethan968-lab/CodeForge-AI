"""Analyze benchmark + ablation results; produce metrics, charts (HTML/SVG),
CSV/JSON copies, and failure-case reports.

Reads:
  evaluation/results/benchmark.jsonl       (main 4-architecture run)
  evaluation/results/ablations.jsonl       (ablation variants)
  evaluation/results/hallucination_verifier.json  (verifier confusion matrix)

Writes (under evaluation/results/ and evaluation/charts/):
  summary_metrics.json / .csv        per-architecture aggregates
  ablation_metrics.json / .csv       per-variant aggregates + deltas
  confusion_matrix.json              verifier matrix (copied)
  failures.md / failures.json        failure cases (errors, abstention misses, unsupported claims)
  charts/*.html                      self-contained charts (no external deps)

Formulas (see evaluation/METRICS.md):
  Recall@K    = |retrieved_topK ∩ relevant| / |relevant|
  MRR         = mean of 1/rank_first_relevant (0 if none)
  Citation precision = citations pointing to real repo files / total citations
  Reference recall   = relevant files appearing in citations / |relevant|
  Unsupported-claim rate = (contradicted + insufficient_evidence) / total claims
  Correct abstention = abstained == abstain_expected
"""

from __future__ import annotations

import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

RESULTS = Path(__file__).resolve().parent / "results"
CHARTS = Path(__file__).resolve().parent / "charts"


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


def _aggregate(rows: list[dict], key: str) -> dict[str, dict]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in rows:
        groups[r.get(key)].append(r)
    out = {}
    for name, rs in groups.items():
        n = len(rs)
        errs = [r for r in rs if r.get("error")]
        out[name or "unknown"] = {
            "n": n,
            "errors": len(errs),
            "abstained": sum(1 for r in rs if r.get("abstained")),
            "abstention_accuracy": _mean(r.get("abstention_correct") for r in rs),
            "retrieval_ms_mean": _mean(r.get("retrieval_ms") for r in rs),
            "generation_ms_mean": _mean(r.get("generation_ms") for r in rs),
            "wall_ms_mean": _mean(r.get("wall_ms") for r in rs),
            "context_chars_mean": _mean(r.get("context_chars") for r in rs),
            "total_tokens_mean": _mean(r.get("total_tokens") for r in rs),
            "retry_count_mean": _mean(r.get("retry_count") for r in rs),
            "recall_at_k_mean": _mean(r.get("recall_at_k") for r in rs),
            "mrr_mean": _mean(r.get("mrr") for r in rs),
            "citation_precision_mean": _mean(r.get("citation_precision") for r in rs),
            "reference_recall_mean": _mean(r.get("reference_recall") for r in rs),
            "claims_total": sum(r.get("claims_total") or 0 for r in rs),
            "claims_supported": sum(r.get("claims_supported") or 0 for r in rs),
            "claims_unsupported": sum(r.get("claims_unsupported") or 0 for r in rs),
            "unsupported_claim_rate": (
                sum(r.get("claims_unsupported") or 0 for r in rs)
                / sum(r.get("claims_total") or 0 for r in rs)
                if sum(r.get("claims_total") or 0 for r in rs) else 0.0
            ),
        }
    return out


def _mean(values) -> float:
    vals = [v for v in values if isinstance(v, (int, float))]
    return round(sum(vals) / len(vals), 4) if vals else 0.0


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    fields = sorted({k for r in rows for k in r})
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow(r)


def _html_chart(
    title: str,
    subtitles: list[str],
    values: list[list[float]],
    xlabel: str,
    ylabel: str,
    ylabels: list[str],
    subtitle_text: str | None = None,
) -> str:
    """Minimal self-contained grouped bar chart as inline SVG (no external deps)."""
    import html as _html

    w, h = 760, 420
    left, right, top, bottom = 80, 20, 30, 70
    plot_w = w - left - right
    plot_h = h - top - bottom
    n_groups = len(subtitles)
    n_series = len(values)
    group_w = plot_w / n_groups if n_groups else plot_w
    bar_w = group_w / n_series * 0.7 if n_series else 0
    max_val = max((max(v) for v in values if v), default=1) or 1

    def esc(value: object) -> str:
        return _html.escape(str(value))

    parts: list[str] = []
    for tick in range(6):
        y = top + plot_h - (plot_h * tick / 5)
        parts.append(
            f'<line x1="{left}" y1="{y:.1f}" x2="{w - right}" y2="{y:.1f}" stroke="#e5e5e5"/>'
        )
        parts.append(
            f'<text x="{left - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="11" fill="#555">'
            f'{max_val * (1 - tick / 5):.3g}</text>'
        )
    parts.append(
        f'<line x1="{left}" y1="{top}" x2="{left}" y2="{top + plot_h}" stroke="#888"/>'
    )
    parts.append(
        f'<line x1="{left}" y1="{top + plot_h}" x2="{w - right}" y2="{top + plot_h}" stroke="#888"/>'
    )

    for gi, group in enumerate(subtitles):
        for bi, values_for_series in enumerate(values):
            value = values_for_series[gi] if gi < len(values_for_series) else 0
            bar_height = (value / max_val) * plot_h if max_val else 0
            x = left + gi * group_w + bi * bar_w + bar_w * 0.15
            y = top + plot_h - bar_height
            hue = (bi * 180 / max(n_series, 1)) % 360
            parts.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w * 0.7:.1f}" '
                f'height="{bar_height:.1f}" fill="hsl({hue:.0f} 70% 55%)" />'
            )
            if bar_height > 0:
                parts.append(
                    f'<text x="{x + bar_w * 0.35:.1f}" y="{y - 4:.1f}" text-anchor="middle" '
                    f'font-size="10" fill="#333">{value:.3g}</text>'
                )
        center = left + gi * group_w + group_w / 2
        label = f'<text x="{center:.1f}" y="{top + plot_h + 18}" text-anchor="middle" font-size="11" fill="#333">{esc(group)}</text>'
        if n_groups > 6:
            label = (
                f'<text x="{center:.1f}" y="{top + plot_h + 18}" text-anchor="end" '
                f'font-size="11" fill="#333" '
                f'transform="rotate(-35 {center:.1f} {top + plot_h + 18})">{esc(group)}</text>'
            )
        parts.append(label)

    parts.append(
        f'<text x="{left + plot_w / 2:.1f}" y="{h - 20}" text-anchor="middle" '
        f'font-size="12" fill="#333">{esc(xlabel)}</text>'
    )
    parts.append(
        f'<text x="18" y="{top + plot_h / 2:.1f}" text-anchor="middle" font-size="12" '
        f'fill="#333" transform="rotate(-90 18 {top + plot_h / 2:.1f})">{esc(ylabel)}</text>'
    )

    legend_items = []
    for bi, label in enumerate(ylabels[:n_series]):
        hue = (bi * 180 / max(n_series, 1)) % 360
        legend_items.append(
            f'<span style="display:inline-block;margin:0 10px 0 0">'
            f'<span style="display:inline-block;width:12px;height:12px;'
            f'background:hsl({hue:.0f} 70% 55%);vertical-align:middle"></span> '
            f'{esc(label)}</span>'
        )
    legend = f'<div style="margin-top:10px">{"".join(legend_items)}</div>'

    return f"""<!doctype html><html><head><meta charset="utf-8">
<style>body{{font-family:system-ui,sans-serif;margin:20px;color:#111}}
svg{{max-width:100%}}</style></head><body>
<h1>{esc(title)}</h1>
<p style="color:#555">{' · '.join(esc(item) for item in subtitles)}{(' — ' + esc(subtitle_text)) if subtitle_text else ''}</p>
<svg viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">
{''.join(parts)}
</svg>
{legend}
<p style="color:#888;font-size:12px">{esc(xlabel)} → {esc(ylabel)}</p>
</body></html>"""


def main() -> int:
    RESULTS.mkdir(exist_ok=True)
    CHARTS.mkdir(parents=True, exist_ok=True)

    bench = _load_jsonl(RESULTS / "benchmark.jsonl")
    ablations = _load_jsonl(RESULTS / "ablations.jsonl")
    verifier_path = RESULTS / "hallucination_verifier.json"
    verifier = json.loads(verifier_path.read_text(encoding="utf-8")) if verifier_path.exists() else None

    report: dict = {"benchmark_rows": len(bench), "ablation_rows": len(ablations)}

    if bench:
        by_arch = _aggregate(bench, "architecture")
        report["by_architecture"] = by_arch
        _write_csv(RESULTS / "summary_metrics.csv",
                   [{"architecture": k, **v} for k, v in by_arch.items()])
        (RESULTS / "summary_metrics.json").write_text(json.dumps(by_arch, indent=2, default=str), encoding="utf-8")

        # Charts: correctness/abstention, retrieval metrics, latency by architecture
        order = ["llm_only", "semantic_rag", "hybrid_rag", "adaptive_hybrid_verified"]
        order = [a for a in order if a in by_arch] + [a for a in by_arch if a not in order]
        labels = [a for a in order]
        # Abstention accuracy & reference recall
        ab_acc = [by_arch[a]["abstention_accuracy"] for a in labels]
        ref_recall = [by_arch[a]["reference_recall_mean"] for a in labels]
        (CHARTS / "abstention_and_recall.html").write_text(_html_chart(
            "Abstention accuracy & reference recall by architecture",
            ["architectures"],
            [ab_acc, ref_recall],
            "architecture", "score",
            ["abstention accuracy", "reference recall"],
        ), encoding="utf-8")
        # Latency: retrieval vs generation
        ret = [by_arch[a]["retrieval_ms_mean"] for a in labels]
        gen = [by_arch[a]["generation_ms_mean"] for a in labels]
        (CHARTS / "latency.html").write_text(_html_chart(
            "Mean retrieval vs generation latency by architecture",
            ["architectures (ms)"],
            [ret, gen],
            "architecture", "milliseconds",
            ["retrieval_ms", "generation_ms"],
        ), encoding="utf-8")
        # Unsupported claim rate (only D has claims; others 0/N-A)
        unsup = [by_arch[a]["unsupported_claim_rate"] for a in labels]
        (CHARTS / "unsupported_claim_rate.html").write_text(_html_chart(
            "Unsupported-claim rate by architecture",
            ["architectures"],
            [unsup],
            "architecture", "rate",
            ["unsupported_claim_rate"],
        ), encoding="utf-8")

    if ablations:
        by_var = _aggregate(ablations, "variant")
        report["by_variant"] = by_var
        _write_csv(RESULTS / "ablation_metrics.csv",
                   [{"variant": k, **v} for k, v in by_var.items()])
        (RESULTS / "ablation_metrics.json").write_text(json.dumps(by_var, indent=2, default=str), encoding="utf-8")
        labels = [v for v in ["llm_only", "semantic_only", "lexical_only", "hybrid_no_verify", "full_adaptive_verified"] if v in by_var]
        labels += [v for v in by_var if v not in labels]
        ref_recall = [by_var[v]["reference_recall_mean"] for v in labels]
        unsup = [by_var[v]["unsupported_claim_rate"] for v in labels]
        (CHARTS / "ablation_recall.html").write_text(_html_chart(
            "Ablation: reference recall by variant",
            ["variants"],
            [ref_recall],
            "variant", "score",
            ["reference_recall"],
        ), encoding="utf-8")
        (CHARTS / "ablation_unsupported.html").write_text(_html_chart(
            "Ablation: unsupported-claim rate by variant",
            ["variants"],
            [unsup],
            "variant", "rate",
            ["unsupported_claim_rate"],
        ), encoding="utf-8")

    if verifier:
        (RESULTS / "confusion_matrix.json").write_text(json.dumps(verifier, indent=2, default=str), encoding="utf-8")
        report["verifier"] = {
            "n": verifier.get("n_examples"),
            "macro": verifier.get("macro"),
            "confusion_matrix": verifier.get("confusion_matrix"),
        }

    # Failure cases: errors, abstention misses, unsupported claims, empty answers
    failures = []
    for r in bench:
        reasons = []
        if r.get("error"):
            reasons.append(f"error: {r['error'][:200]}")
        if r.get("abstain_expected") and not r.get("abstained"):
            reasons.append("failed to abstain on unanswerable question")
        if not r.get("abstain_expected") and r.get("abstained"):
            reasons.append("abstained on answerable question")
        if (r.get("claims_total") or 0) and r.get("claims_unsupported"):
            reasons.append(f"{r['claims_unsupported']}/{r['claims_total']} claims unsupported")
        if reasons:
            failures.append({
                "question_id": r.get("question_id"),
                "architecture": r.get("architecture"),
                "category": r.get("category"),
                "reasons": reasons,
                "answer_chars": r.get("answer_chars"),
            })
    (RESULTS / "failures.json").write_text(json.dumps(failures, indent=2, default=str), encoding="utf-8")
    lines = ["# Failure cases", "", f"Total flagged rows: {len(failures)}", ""]
    for f in failures[:200]:
        lines.append(f"- {f['question_id']} / {f['architecture']} ({f['category']}): {'; '.join(f['reasons'])}")
    (RESULTS / "failures.md").write_text("\n".join(lines), encoding="utf-8")

    (RESULTS / "analysis_summary.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    print(f"Analyzed {len(bench)} benchmark rows, {len(ablations)} ablation rows, verifier={'yes' if verifier else 'no'}")
    print(f"Failures flagged: {len(failures)}")
    print(f"Results: {RESULTS}")
    print(f"Charts: {CHARTS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
