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


def _html_chart(title: str, subtitles: list[str], values: list[list[float]], xlabel: str, ylabel: str, ylabels: list[str]) -> str:
    """Minimal self-contained bar chart as inline SVG (no external deps)."""
    import html as _html

    w, h = 720, 360
    pad = 60
    n_groups = len(subtitles)
    n_bars = len(values[0]) if values else 0
    group_w = (w - pad * 2) / max(n_groups, 1)
    bar_w = group_w / max(n_bars, 1) * 0.7
    max_val = max((max(v) for v in values if v), default=1) or 1
    bars_svg = []
    for gi, sub in enumerate(subtitles):
        for bi, vals in enumerate(values):
            if bi >= len(vals):
                continue
            v = vals[bi] if bi < len(vals) else 0
            bh = (v / max_val) * (h - pad * 2)
            x = pad + gi * group_w + bi * bar_w + bar_w * 0.15
            y = h - pad - bh
            bars_svg.append(
                f'<rect x="{x:.1f}" y="{y:.1f}" width="{bar_w*0.7:.1f}" height="{bh:.1f}" '
                f'fill="hsl({(bi*180/max(n_bars,1)):.0f} 70% 55%)" />'
            )
    legend = "".join(
        f'<span style="display:inline-block;margin:0 10px 0 0">'
        f'<span style="display:inline-block;width:12px;height:12px;background:hsl({bi*180/max(n_bars,1)} 70% 55%);vertical-align:middle"></span>'
        f' { _html.escape(ylabels[bi] if bi < len(ylabels) else str(bi))}</span>'
        for bi in range(n_bars)
    )
    return f"""<!doctype html><html><head><meta charset="utf-8">
<style>body{{font-family:system-ui,sans-serif;margin:20px;color:#111}}
svg{{max-width:100%}}</style></head><body>
<h1>{_html.escape(title)}</h1>
<p style="color:#555">{_html.escape(' · '.join(subtitles))}</p>
<svg viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">
  <line x1="{pad}" y1="{h-pad}" x2="{w-pad}" y2="{h-pad}" stroke="#888"/>
  <line x1="{pad}" y1="{pad}" x2="{pad}" y2="{h-pad}" stroke="#888"/>
  {''.join(bars_svg)}
</svg>
<div>{legend}</div>
<p style="color:#888;font-size:12px">{ _html.escape(xlabel) } → ; { _html.escape(ylabel) } (scaled)</p>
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
