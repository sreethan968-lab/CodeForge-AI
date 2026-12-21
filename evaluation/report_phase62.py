"""Generate the Phase 6.2 research report and metrics JSON.

Reads a versioned experiment (default phase6.2, or pilot-fixed) through the same
canonical-row/confidence-interval logic as the dashboard, adds per-known-issue
rows from the raw JSONL, and writes a JSON report plus Markdown findings/full
reports. Re-run after the full background experiment completes or pauses/resumes.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from evaluation import dashboard_data

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "evaluation" / "reports"


def _fmt(value: Any, digits: int = 3) -> str:
    if value is None:
        return "N/A"
    if isinstance(value, dict):
        value = value.get("estimate")
    if not isinstance(value, (int, float)):
        return str(value)
    return f"{value:.{digits}f}"


def _ci(value: Any) -> str:
    if not isinstance(value, dict):
        return "N/A"
    low = value.get("ci_low")
    high = value.get("ci_high")
    if low is None or high is None:
        return "N/A"
    return f"{_fmt(low)} to {_fmt(high)}"


def _estimate(value: Any) -> float | None:
    if isinstance(value, dict):
        value = value.get("estimate")
    return float(value) if isinstance(value, (int, float)) else None


def _load_experiment(experiment: str):
    directory, manifest, status = dashboard_data._load_experiment(experiment)
    version = (
        manifest.get("experiment_version")
        if isinstance(manifest, dict) and manifest.get("experiment_version")
        else status.get("experiment_version") if isinstance(status, dict) else None
    )
    benchmark, ablations = dashboard_data._suite_rows(directory, version)
    rows = benchmark + ablations
    return directory, manifest, status, benchmark, ablations, rows


def _find(rows: list[dict[str, Any]], question_id: str, config: str) -> dict[str, Any] | None:
    for row in rows:
        if row.get("question_id") == question_id and str(row.get("config")) == config:
            return row
    return None


def _known_issue_rows(experiment: str) -> list[dict[str, Any]]:
    _, _, _, benchmark, ablations, rows = _load_experiment(experiment)
    specs = [
        ("cu-002", "adaptive_hybrid_verified", "benchmark"),
        ("am-001", "adaptive_hybrid_verified", "benchmark"),
        ("am-003", "adaptive_hybrid_verified", "benchmark"),
        ("mf-002", "adaptive_hybrid_verified", "benchmark"),
        ("cu-005", "adaptive_hybrid_verified", "benchmark"),
        ("am-001", "full_adaptive_verified", "ablations"),
        ("am-003", "full_adaptive_verified", "ablations"),
        ("mf-002", "full_adaptive_verified", "ablations"),
        ("cu-005", "full_adaptive_verified", "ablations"),
    ]
    output: list[dict[str, Any]] = []
    for question_id, config, suite in specs:
        row = _find(rows, question_id, config)
        if row is None:
            continue
        evidence = row.get("evidence") or {}
        assessment = row.get("evidence_assessment") or evidence.get("evidence_assessment") or {}
        trace = evidence.get("retrieval_trace") or row.get("retrieval_trace") or []
        output.append(
            {
                "question_id": question_id,
                "config": config,
                "suite": suite,
                "question": row.get("question"),
                "question_original": row.get("question_original"),
                "correction_id": row.get("correction_id"),
                "abstained": row.get("abstained"),
                "abstain_expected": row.get("abstain_expected"),
                "abstention_correct": row.get("abstention_correct"),
                "retry_count": row.get("retry_count"),
                "evidence_status": row.get("evidence_status"),
                "reference_recall": row.get("reference_recall"),
                "citation_precision": row.get("citation_precision"),
                "citation_count": len(row.get("citations") or []),
                "evidence_citation_count": len((evidence.get("citations") or [])),
                "missing_entity_count": len(row.get("missing_entities") or []),
                "blocking_claim_count": len(row.get("blocking_claims") or []),
                "claims_total": row.get("claims_total"),
                "claims_supported": row.get("claims_supported"),
                "claims_unsupported": row.get("claims_unsupported"),
                "answer_chars": len(row.get("answer") or ""),
                "trace_steps": len(trace),
                "quality": assessment.get("quality"),
                "missing_entities": row.get("missing_entities") or [],
                "blocking_claims": row.get("blocking_claims") or [],
                "has_evidence": bool(evidence.get("citations") or row.get("citations")),
            }
        )
    return output


def _comparison_table(payload: dict[str, Any]) -> list[str]:
    before = payload.get("before_after_phase61_after", {})
    by_config = before.get("by_config", {})
    lines = [
        "| Config | Metric | Before | After | Delta | 95% CI | Pairs |",
        "|---|---|---|---|---|---|---|",
    ]
    for config, entry in by_config.items():
        for comparison in entry.get("comparisons", []):
            if comparison.get("delta") is None:
                continue
            lines.append(
                f"| {config} | {comparison.get('metric')} | {_fmt(comparison.get('before'))} | "
                f"{_fmt(comparison.get('after'))} | {_fmt(comparison.get('delta'))} | "
                f"{_ci(comparison)} | {comparison.get('n_pairs')} |"
            )
    return lines


def _metric_table(payload: dict[str, Any]) -> list[str]:
    lines = [
        "| Config / suite | n | Abstention acc. (95% CI) | Reference recall (95% CI) | Citation precision (95% CI) | Unsupported rate (95% CI) | Wall ms mean (95% CI) | Retry rows |",
        "|---|---|---|---|---|---|---|---|",
    ]
    raw = payload.get("summary", {}).get("by_suite_config", {})
    entries: list[tuple[str, dict[str, Any]]] = []
    for suite, configs in raw.items():
        if isinstance(configs, dict) and configs and all(
            isinstance(value, dict) and "n" in value for value in configs.values()
        ):
            for config, aggregate in sorted(configs.items()):
                entries.append((f"{suite}/{config}", aggregate))
        else:
            entries.append((str(suite), configs))
    for key, aggregate in sorted(entries):
        lines.append(
            f"| {key} | {aggregate.get('n', 0)} | "
            f"{_fmt(_estimate(aggregate.get('abstention_accuracy')))} ({_ci(aggregate.get('abstention_accuracy'))}) | "
            f"{_fmt(_estimate(aggregate.get('reference_recall_mean')))} ({_ci(aggregate.get('reference_recall_mean'))}) | "
            f"{_fmt(_estimate(aggregate.get('citation_precision_mean')))} ({_ci(aggregate.get('citation_precision_mean'))}) | "
            f"{_fmt(_estimate(aggregate.get('unsupported_claim_rate')))} ({_ci(aggregate.get('unsupported_claim_rate'))}) | "
            f"{_fmt(_estimate(aggregate.get('wall_ms_mean')), 0)} ({_ci(aggregate.get('wall_ms_mean'))}) | "
            f"{aggregate.get('retry_rows', 0)} |"
        )
    return lines


def _split_table(payload: dict[str, Any]) -> list[str]:
    summary = payload.get("summary", {})
    splits = summary.get("by_split") or payload.get("by_split") or {}
    lines = [
        "| Split | Rows | Errors | Abstained | Abstention acc. | Citation precision | Reference recall | Unsupported rate | Wall ms mean | Retry rows |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for split in ("development", "held_out"):
        data = splits.get(split) or {}
        lines.append(
            f"| {split} | {data.get('n', 0)} | {data.get('errors', 0)} | {data.get('abstained', 0)} | "
            f"{_fmt(_estimate(data.get('abstention_accuracy')))} | "
            f"{_fmt(_estimate(data.get('citation_precision_mean')))} | "
            f"{_fmt(_estimate(data.get('reference_recall_mean')))} | "
            f"{_fmt(_estimate(data.get('unsupported_claim_rate')))} | "
            f"{_fmt(_estimate(data.get('wall_ms_mean')), 0)} | {data.get('retry_rows', 0)} |"
        )
    return lines


def _failure_table(payload: dict[str, Any]) -> list[str]:
    failures = payload.get("summary", {}).get("failures", {})
    lines = [
        f"Total flagged rows: **{failures.get('total_failure_rows', 0)}** "
        f"({failures.get('false_abstentions', 0)} false abstentions, "
        f"{failures.get('abstention_misses', 0)} abstention misses, "
        f"{failures.get('unsupported_claim_rows', 0)} unsupported-claim rows, "
        f"{failures.get('blocking_claim_rows', 0)} blocking-claim rows, "
        f"{failures.get('error_rows', 0)} errors).",
        "",
        "| Reason | Rows |",
        "|---|---|",
    ]
    for reason, count in sorted(failures.get("by_reason", {}).items()):
        lines.append(f"| {reason} | {count} |")
    return lines


def _known_issue_markdown(rows: list[dict[str, Any]]) -> list[str]:
    lines = [
        "| Question | Config | Suite | Abstained | Expected | Correct | Retries | Status | Recall | Citations | Missing | Blocking | Correction |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in rows:
        lines.append(
            f"| {row['question_id']} | {row['config']} | {row['suite']} | "
            f"{row['abstained']} | {row['abstain_expected']} | {row['abstention_correct']} | "
            f"{row['retry_count']} | {row['evidence_status']} | {_fmt(row.get('reference_recall'))} | "
            f"{row['citation_count']} | {row['missing_entity_count']} | "
            f"{row['blocking_claim_count']} | {row.get('correction_id') or '—'} |"
        )
    return lines


def build_report(experiment: str) -> dict[str, Any]:
    directory, manifest, status, benchmark, ablations, rows = _load_experiment(experiment)
    payload = dashboard_data.build_dashboard_payload(experiment)
    known = _known_issue_rows(experiment)
    scope = payload.get("scope", {})
    experiment_meta = payload.get("experiment", {})
    summary = payload.get("summary", {})
    overall = summary.get("overall", {})
    adaptive = summary.get("abstention_adaptive", {})
    failures = summary.get("failures", {})
    before = payload.get("before_after_phase61_after", {})
    corrections = payload.get("corrections", {})
    splits = dashboard_data._load_splits()

    complete = bool(scope.get("complete"))
    state = experiment_meta.get("state") or ("complete" if complete else "unknown")
    progress = (
        f"{scope.get('completed_pairs')} / {scope.get('expected_pairs')} pairs "
        f"({_fmt(experiment_meta.get('percent_complete'), 4)})"
    )

    metric_lines = _metric_table(payload)
    split_lines = _split_table(payload)
    comparison_lines = _comparison_table(payload)
    failure_lines = _failure_table(payload)
    known_lines = _known_issue_markdown(known)

    report = {
        "label": "PHASE6_2_RESEARCH_REPORT",
        "experiment": experiment,
        "experiment_query": experiment_meta.get("query"),
        "experiment_version": experiment_meta.get("experiment_version"),
        "state": state,
        "complete": complete,
        "generated_at": dashboard_data._utc(),
        "directory": str(directory.relative_to(ROOT)) if directory.exists() else None,
        "manifest": manifest,
        "status": status,
        "scope": scope,
        "progress": progress,
        "model": experiment_meta.get("model"),
        "index": experiment_meta.get("index"),
        "frozen_index": experiment_meta.get("frozen_index"),
        "git_commit": experiment_meta.get("git_commit"),
        "dataset_correction_version": experiment_meta.get("dataset_correction_version"),
        "splits": {
            "definition": splits,
            "by_split": summary.get("by_split", {}),
            "held_out_question_ids": experiment_meta.get("held_out_question_ids") or [],
        },
        "corrections": corrections,
        "overall": overall,
        "abstention_adaptive": adaptive,
        "abstention_all": summary.get("abstention", {}),
        "abstention_by_config": summary.get("abstention_by_config", {}),
        "abstention_by_suite_config": summary.get("abstention_by_suite_config", {}),
        "claim_verification_confusion": summary.get("claim_verification_confusion"),
        "failures": failures,
        "failure_examples": failures.get("examples", [])[:50],
        "by_suite_config": summary.get("by_suite_config", {}),
        "by_category": summary.get("by_category", {}),
        "by_repo": summary.get("by_repo", {}),
        "by_split": summary.get("by_split", {}),
        "before_after_phase61_after": before,
        "known_issue_rows": known,
        "row_counts": {
            "benchmark": len(benchmark),
            "ablations": len(ablations),
            "total": len(rows),
        },
        "notes": payload.get("notes", []),
    }

    safe = experiment.replace("/", "__")
    REPORTS.mkdir(parents=True, exist_ok=True)
    json_path = directory / "phase62_report.json"
    json_path.write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")

    status_banner = (
        "**COMPLETE.**"
        if complete
        else f"**INCOMPLETE / {state.upper()} — {progress}.** These are partial results; "
        "the dashboard shows live progress and ETA, and this report must be regenerated after completion."
    )

    markdown = f"""# PHASE 6.2 Research Report — {experiment}

> {status_banner}

- **Generated:** {report['generated_at']}
- **Experiment:** `{experiment}` (query `{experiment_meta.get('query')}`, version `{experiment_meta.get('experiment_version')}`)
- **State:** {state} · **Progress:** {progress}
- **Scope:** {scope.get('questions')} questions · {scope.get('config_pairs')} suite/config pairs · {scope.get('rows')} rows
- **Model / embeddings:** {json.dumps(experiment_meta.get('model'), default=str)} / {json.dumps(experiment_meta.get('index'), default=str)}
- **Frozen index:** {json.dumps(experiment_meta.get('frozen_index'), default=str)}
- **Git commit:** {experiment_meta.get('git_commit') or 'N/A'}
- **Dataset corrections:** {experiment_meta.get('dataset_correction_version')} · {len(corrections.get('corrections', []))} correction(s)
- **Splits:** development {len(splits.get('development', []))} / held-out {len(splits.get('held_out', []))}

## 1. Executive summary

The Phase 6.2 experiment uses the frozen index, versioned cu-002 correction, adaptive evidence-preservation/retry merge, generic-basename claim handling, and re-export import detection. The full 100-question, 9-configuration design has {scope.get('expected_pairs')} expected pairs; the current run has {scope.get('completed_pairs')} complete rows. Metrics below are computed from canonical valid rows with bootstrap confidence intervals (800 row resamples, seed 20261220; paired before/after uses 600 question-ID resamples). Claim verification N/A means the configuration does not run verification.

## 2. Data and provenance

- **Rows:** benchmark {len(benchmark)} · ablations {len(ablations)} · total {len(rows)}.
- **Completeness:** {progress}; complete={complete}.
- **Corrections:** {json.dumps(corrections.get('corrections', []), default=str)[:2000]}...
- **Held-out:** {len(experiment_meta.get('held_out_question_ids') or [])} question IDs; {len(splits.get('held_out', []))} in the split definition. Held-out rows are reported separately and were not used for pilot/algorithm tuning.
- **Evidence:** each row can carry full citations, snippets, object IDs, retrieval traces, and evidence assessments via the detail endpoint/dashboard. The experiment JSONL includes these for Phase 6.2 rows.

## 3. Main metrics with confidence intervals

{chr(10).join(metric_lines)}

Adaptive-only abstention: precision {_fmt(_estimate(adaptive.get('precision')))}, recall {_fmt(_estimate(adaptive.get('recall')))},
F1 {_fmt(_estimate(adaptive.get('f1')))}, accuracy {_fmt(_estimate(adaptive.get('accuracy')))},
support {json.dumps(adaptive.get('support', {}), sort_keys=True)}.

Overall aggregate: n={overall.get('n', 0)}, abstention accuracy {_fmt(_estimate(overall.get('abstention_accuracy')))} ({_ci(overall.get('abstention_accuracy'))}),
reference recall {_fmt(_estimate(overall.get('reference_recall_mean')))} ({_ci(overall.get('reference_recall_mean'))}),
unsupported claim rate {_fmt(_estimate(overall.get('unsupported_claim_rate')))} ({_ci(overall.get('unsupported_claim_rate'))}),
wall ms mean {_fmt(_estimate(overall.get('wall_ms_mean')), 0)} ({_ci(overall.get('wall_ms_mean'))}).

## 4. Abstention and confusion matrices

- Abstention is positive when the system abstains. Adaptive-only precision/recall/F1 are reported above; per-config and per-suite/config matrices are in `summary.abstention_by_config` / `summary.abstention_by_suite_config` and in the dashboard.
- Claim-verification confusion matrix (156-example labelled verifier): {json.dumps((summary.get('claim_verification_confusion') or {}).get('confusion_matrix', {}), sort_keys=True)[:2000]}...

## 5. Failure analysis

{chr(10).join(failure_lines)}

Failure examples and per-config/reason breakdowns are in `summary.failures` and the dashboard. False abstentions and abstention misses are counted separately from unsupported/blocking claims and errors.

## 6. Held-out metrics (reported separately)

{chr(10).join(split_lines)}

Held-out rows are reported separately and are not mixed into the main table; development/held-out counts use the same canonical valid rows and bootstrap logic.

## 7. Before/after vs Phase 6.1 after (n=30)

{chr(10).join(comparison_lines) if comparison_lines else 'No paired comparisons available.'}

The comparison uses only common (question_id, config) pairs and paired bootstrap over question IDs. Phase 6.1 after is the 30-question frozen-index baseline; Phase 6.2 is the new experiment/version. Deltas are descriptive for the overlap and do not replace a full 100-question paired comparison.

## 8. Known-issue investigation and corrections

### cu-002 dataset/snapshot mismatch

The original item asks about `get_path_params` in `fastapi/routing.py`. The pinned blob
(`e29b1d58a866b7fa304b35ed09ff1de91b0f1458`, 284,922 bytes, 6,963 lines) defines `APIRoute`
at line 1216 but not `get_path_params`. A versioned correction
(`cu-002-snapshot-2026-12-19`) changes the item to `get_request_handler` (which exists at
line 406) and adds `fastapi/dependencies/utils.py` for dependency resolution. The original
dataset entry is preserved; the correction is opt-in via `load_questions(apply_corrections=True)`
and recorded in rows/manifests. Phase 6.1 retains the original item/result.

### am-001 open-ended middleware question (empty reference paths)

The dataset entry is ambiguous with `relevant_files: []`; the expected answer is open. The full
adaptive row retrieved `docs_src/middleware/tutorial001.py` plus telemetry/middleware/background-task
sources, described a pure ASGI/`@app.middleware("http")` timer, and included the tutorial example.
Evidence is sufficient with 8 citations; 5 claims were checked (4 supported, 1 non-blocking
unsupported), with no missing/blocking entities. Recall is 0.0 because the dataset has no reference
paths to match, not because the row abstained or missed the source. The separate re-export and
`__init__.py` basename fixes address import/path ambiguity elsewhere; they are not the cause of this
row's 0.0 recall.

### am-003 open-ended structure question (empty reference paths)

The dataset entry is ambiguous with `relevant_files: []`; the expected answer is open. The full
adaptive and full_adaptive rows retrieved `docs/en/docs/tutorial/bigger-applications.md`,
`fastapi/routing.py`, `fastapi/applications.py`, and `docs_src/bigger_applications/app/main.py`, and
described APIRouter/`include_router` plus feature/directory organization. Evidence is sufficient
with 8 citations; full_adaptive has 5/5 supported claims, while adaptive has 5 supported and 1
non-blocking insufficient claim, with no missing/blocking entities. Recall is 0.0 because there are
no reference paths to match, not because the row abstained or missed the source. The `__init__.py`
basename rule is a verifier behavior for ambiguous paths, not the cause of this row's recall.

### Adaptive recall below hybrid

The retry path retrieved a fresh hybrid result and replaced the refined/initial citation set,
discarding useful evidence. The retry now merges previous citations before reranking and
assessment, with trace fields `previous_citation_count`, `fresh_citation_count`,
`merged_citation_count`, and `merged_from_previous`. This preserves evidence subject to the
existing relevance/context limits and restores recall for questions such as mf-002/cu-005.
The full_adaptive_verified ablation rows now copy the adaptive trace/assessment/quality fields.

### Known-issue rows

{chr(10).join(known_lines)}

Missing/blocking counts are from the benchmark adaptive row (or the ablation row when present).
An abstention with zero missing/blocking can still be a policy outcome; inspect the answer and
trace in the dashboard. The full/held-out results are authoritative once the experiment completes.

## 9. Limitations

- **Completeness/versioning:** this report is generated from the selected experiment. If the run
  is incomplete/partial, metrics are not final; regenerate after completion or after a paused
  resume. Experiment changes are versioned in the directory/experiment version; prior Phase 6.1
  results remain preserved.
- **Design:** 100 questions, 9 configurations, 80 development / 20 held-out. The 30 preliminary
  questions were development/over-sampled; the full run reruns all 100 for a consistent version.
  Bootstrap intervals quantify row sampling uncertainty, not distribution shift or human judgment.
- **Before/after:** the Phase 6.1 baseline is n=30; paired comparisons cover common question/config
  pairs only. Latency is machine/model-load dependent; Ollama reports zero token usage, so token/cost
  metrics are unavailable (use latency/context_chars).
- **Verification:** claim verification is deterministic and snapshot-based; behavioral claims remain
  non-blocking/insufficient. The 156-example labelled verifier set is a regression/sanity set, not a
  production accuracy estimate. Snippet/import/revision provenance is preserved for Phase 6.2 rows.
- **Index consistency:** the live database was restored from the frozen copy when its byte hash drifted
  after test activity; all table counts matched the frozen copy. The manifest was refreshed with the
  frozen hash and a refreeze record; Phase 6.1 artifacts retain their original manifest.
- **No human evaluation, significance testing, or paid/additional models.** Results use local Ollama
  models and the existing frozen index. Do not treat the metrics as production accuracy.

## 9. Reproducibility

```powershell
# Run/resume the Phase 6.2 experiment (all 100 questions, both suites)
python evaluation\run_phase62.py --all --suite both --results-dir evaluation/results/phase6.2 --experiment-version phase6.2

# Pause/resume via the control file or the dashboard API
# pause.flag in the experiment directory; POST /api/evaluation/pause|resume

# Regenerate this report and the dashboard payload
python evaluation\report_phase62.py --experiment phase6.2
python -m evaluation.dashboard_data --experiment phase6.2
```

The runner appends valid rows, skips completed pairs for the same experiment version, records errors
in `errors.jsonl`, writes `run_status.json` after every row with throughput/ETA, and honors a pause
file between rows. A lock file prevents concurrent inference.
"""

    summary_path = REPORTS / "PHASE6.2_FINDINGS_SUMMARY.md"
    summary_path.write_text(
        f"""# PHASE 6.2 Findings Summary — {experiment}

**{state.upper()}** · {progress} · {scope.get('rows')} rows · {scope.get('questions')} questions.
Complete: {str(complete).lower()}. Generated: {report['generated_at']}.

- Adaptive abstention: P {_fmt(_estimate(adaptive.get('precision')))} · R {_fmt(_estimate(adaptive.get('recall')))} · F1 {_fmt(_estimate(adaptive.get('f1')))}.
- Overall reference recall {_fmt(_estimate(overall.get('reference_recall_mean')))} ({_ci(overall.get('reference_recall_mean'))}); unsupported claim rate {_fmt(_estimate(overall.get('unsupported_claim_rate')))} ({_ci(overall.get('unsupported_claim_rate'))}).
- Failures: {failures.get('total_failure_rows', 0)} flagged rows ({failures.get('false_abstentions', 0)} false abstentions, {failures.get('abstention_misses', 0)} misses, {failures.get('unsupported_claim_rows', 0)} unsupported-claim rows, {failures.get('error_rows', 0)} errors).
- Before/after paired comparisons: {len(comparison_lines) - 2} table rows (see the full report).
- Known issues: cu-002 versioned correction; am-001 and am-003 are open-ended items with empty reference paths (0.0 recall is a reference gap, not abstention); re-export/`__init__.py` verifier fixes; adaptive retry citation merge. See the full report and dashboard.
- Limitations: incomplete/partial state is labeled; bootstrap CIs; n=100 with 80 dev/20 held-out; no human/significance testing; Ollama token usage is zero; full run must complete before final claims.

Full report: `{REPORTS / f'PHASE6.2_{safe}_REPORT.md'}`. JSON: `{json_path.relative_to(ROOT)}`.
""",
        encoding="utf-8",
    )
    full_path = REPORTS / f"PHASE6.2_{safe}_REPORT.md"
    full_path.write_text(markdown.replace("\r\n", "\n"), encoding="utf-8", newline="\n")

    print(f"Wrote {json_path}")
    print(f"Wrote {full_path}")
    print(f"Wrote {summary_path}")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", default="phase6.2")
    args = parser.parse_args()
    build_report(args.experiment)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())