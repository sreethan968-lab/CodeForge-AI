"""Phase 6.3: fresh claim verification of saved Phase 6.2 answers.

This script does not regenerate answers. It re-runs the existing deterministic
claim-verification methodology over every saved answer in the full Phase 6.2
result set, using the indexed files/objects from the pinned repository revisions.

The deterministic verifier returns three classes: supported, contradicted, and
insufficient_evidence. For the requested four-way distinction this report uses:

  supported               verifier.classification == supported
  factual_errors          verifier.classification == contradicted
  insufficient_evidence   verifier.classification == insufficient_evidence
  unsupported_aggregate   factual_errors + insufficient_evidence (all non-supported)

Thus unsupported_aggregate is an umbrella count, not a fourth verifier class.
Claims with no extracted claims, verification errors, or missing answers are
reported as unavailable rather than silently treated as supported.

Outputs (new files; Phase 6.2 results are not modified):
  evaluation/results/phase63/saved_answer_claim_verification.jsonl
  evaluation/results/phase63/saved_answer_claim_verification_summary.json
  evaluation/results/phase63/SAVED_ANSWER_CLAIM_VERIFICATION.md
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from evaluation.dataset import REPOSITORIES  # noqa: E402
from app.services.claim_verification import verify_answer  # noqa: E402
from app.services.file_storage import list_files  # noqa: E402
from app.services.repository_service import WORKSPACE  # noqa: E402


CLASSIFICATIONS = ("supported", "contradicted", "insufficient_evidence")


def load_rows() -> list[dict[str, Any]]:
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
    return rows


def classify(report: Any) -> dict[str, int]:
    counts = Counter(result.classification for result in report.results)
    supported = int(counts.get("supported", 0))
    contradicted = int(counts.get("contradicted", 0))
    insufficient = int(counts.get("insufficient_evidence", 0))
    return {
        "claims_total": len(report.results),
        "supported": supported,
        "contradicted": contradicted,
        "insufficient_evidence": insufficient,
        "factual_errors": contradicted,
        "unsupported_aggregate": contradicted + insufficient,
        "unsupported_not_contradicted": insufficient,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--limit",
        type=int,
        default=None,
        help="Verify only the first N rows (for smoke tests).",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=REPO_ROOT / "evaluation" / "results" / "phase63",
    )
    args = parser.parse_args()

    rows = load_rows()
    if args.limit is not None:
        rows = rows[: args.limit]

    files_cache: dict[str, list[Any]] = {}
    repo_paths: dict[str, Path] = {}
    for name, repo in REPOSITORIES.items():
        repo_id = repo["id"]
        repo_paths[name] = WORKSPACE / repo_id
        files_cache[name] = list_files(repo_id)

    out_dir: Path = args.output_dir
    out_dir.mkdir(parents=True, exist_ok=True)
    jsonl_path = out_dir / "saved_answer_claim_verification.jsonl"
    summary_path = out_dir / "saved_answer_claim_verification_summary.json"
    report_path = out_dir / "SAVED_ANSWER_CLAIM_VERIFICATION.md"

    started = time.perf_counter()
    output_rows: list[dict[str, Any]] = []
    by_suite_config_split: dict[tuple[str, str, str], dict[str, Any]] = {}
    class_totals: Counter[str] = Counter()
    status_totals: Counter[str] = Counter()
    original_absent = 0
    disagreements = 0
    claim_count_deltas: Counter[int] = Counter()
    contradictions: list[dict[str, Any]] = []
    insufficient: list[dict[str, Any]] = []
    unavailable: list[dict[str, Any]] = []
    disagreement_details: list[dict[str, Any]] = []
    original_claim_rows = 0
    original_claims_but_fresh_unavailable = 0

    for index, row in enumerate(rows, start=1):
        repo_name = str(row.get("repo") or "")
        repo_id = REPOSITORIES.get(repo_name, {}).get("id")
        base = {
            "suite": row.get("_suite"),
            "question_id": row.get("question_id"),
            "repo": repo_name,
            "repository_id": repo_id,
            "architecture": row.get("architecture"),
            "split": row.get("split"),
            "abstained": bool(row.get("abstained")),
            "retry_count": int(row.get("retry_count") or 0),
            "wall_ms": row.get("wall_ms"),
            "answer_chars": len(row.get("answer") or ""),
            "citation_count": len(row.get("citations") or []),
            "original_claims_total": int(row.get("claims_total") or 0),
            "original_claims_supported": int(row.get("claims_supported") or 0),
            "original_claims_unsupported": int(row.get("claims_unsupported") or 0),
        }
        if repo_id is None:
            status = "unknown_repository"
            result_row = {**base, "verification_status": status, "error": "Unknown repository name"}
            unavailable.append({"question_id": row.get("question_id"), "architecture": row.get("architecture"), "status": status})
        elif not (row.get("answer") or "").strip():
            status = "no_answer"
            result_row = {**base, "verification_status": status, "error": "Empty saved answer"}
            unavailable.append({"question_id": row.get("question_id"), "architecture": row.get("architecture"), "status": status})
        else:
            context_paths = [
                str(citation.get("path"))
                for citation in (row.get("citations") or [])
                if citation.get("path")
            ] or None
            started = time.perf_counter()
            try:
                report = verify_answer(
                    repository_id=repo_id,
                    repository_path=repo_paths[repo_name],
                    indexed_files=files_cache[repo_name],
                    answer=row["answer"],
                    context_paths=context_paths,
                )
                elapsed = round((time.perf_counter() - started) * 1000, 3)
                counts = classify(report)
                status = "verified" if counts["claims_total"] else "no_claims_extracted"
                result_row = {
                    **base,
                    "verification_status": status,
                    "verification_seconds": elapsed,
                    **counts,
                    "claims": [result.to_dict() for result in report.results],
                }
                if counts["claims_total"] == 0:
                    unavailable.append(
                        {
                            "question_id": row.get("question_id"),
                            "architecture": row.get("architecture"),
                            "status": status,
                            "answer_chars": base["answer_chars"],
                        }
                    )
                for result in report.results:
                    if result.classification == "contradicted":
                        contradictions.append(
                            {
                                "question_id": row.get("question_id"),
                                "architecture": row.get("architecture"),
                                "claim_id": result.claim_id,
                                "claim_type": result.claim_type,
                                "claim_text": result.claim_text,
                                "reason": result.reason,
                                "evidence": [item.to_dict() for item in result.evidence],
                            }
                        )
                    elif result.classification == "insufficient_evidence":
                        insufficient.append(
                            {
                                "question_id": row.get("question_id"),
                                "architecture": row.get("architecture"),
                                "claim_id": result.claim_id,
                                "claim_type": result.claim_type,
                                "claim_text": result.claim_text,
                                "reason": result.reason,
                                "evidence": [item.to_dict() for item in result.evidence],
                            }
                        )
            except Exception as exc:  # noqa: BLE001 - report per-row unavailability
                elapsed = round((time.perf_counter() - started) * 1000, 3)
                status = "verification_error"
                result_row = {
                    **base,
                    "verification_status": status,
                    "verification_seconds": elapsed,
                    "error": str(exc),
                    "claims_total": 0,
                    "supported": 0,
                    "contradicted": 0,
                    "insufficient_evidence": 0,
                    "factual_errors": 0,
                    "unsupported_aggregate": 0,
                    "unsupported_not_contradicted": 0,
                    "claims": [],
                }
                unavailable.append(
                    {
                        "question_id": row.get("question_id"),
                        "architecture": row.get("architecture"),
                        "status": status,
                        "error": str(exc),
                    }
                )

        if result_row["verification_status"] == "verified":
            class_totals.update(
                {
                    "claims_total": result_row["claims_total"],
                    "supported": result_row["supported"],
                    "contradicted": result_row["contradicted"],
                    "insufficient_evidence": result_row["insufficient_evidence"],
                    "factual_errors": result_row["factual_errors"],
                    "unsupported_aggregate": result_row["unsupported_aggregate"],
                    "unsupported_not_contradicted": result_row["unsupported_not_contradicted"],
                }
            )
            if result_row["original_claims_total"] == 0:
                original_absent += 1
            else:
                original_claim_rows += 1
                if (
                    result_row["supported"] != result_row["original_claims_supported"]
                    or result_row["unsupported_aggregate"] != result_row["original_claims_unsupported"]
                ):
                    disagreements += 1
                    disagreement_details.append(
                        {
                            "question_id": row.get("question_id"),
                            "architecture": row.get("architecture"),
                            "split": row.get("split"),
                            "status": "verified_disagreement",
                            "original_claims_total": result_row["original_claims_total"],
                            "original_claims_supported": result_row["original_claims_supported"],
                            "original_claims_unsupported": result_row["original_claims_unsupported"],
                            "fresh_claims_total": result_row["claims_total"],
                            "fresh_supported": result_row["supported"],
                            "fresh_unsupported_aggregate": result_row["unsupported_aggregate"],
                        }
                    )
        else:
            status_totals[result_row["verification_status"]] += 1
            if result_row["original_claims_total"] > 0:
                original_claims_but_fresh_unavailable += 1
                disagreement_details.append(
                    {
                        "question_id": row.get("question_id"),
                        "architecture": row.get("architecture"),
                        "split": row.get("split"),
                        "status": result_row["verification_status"],
                        "original_claims_total": result_row["original_claims_total"],
                        "original_claims_supported": result_row["original_claims_supported"],
                        "original_claims_unsupported": result_row["original_claims_unsupported"],
                        "fresh_claims_total": 0,
                        "fresh_supported": 0,
                        "fresh_unsupported_aggregate": 0,
                    }
                )
        claim_count_deltas[result_row["claims_total"] - result_row["original_claims_total"]] += 1

        key = (str(row.get("_suite")), str(row.get("architecture")), str(row.get("split")))
        bucket = by_suite_config_split.setdefault(
            key,
            {
                "rows": 0,
                "verified_rows": 0,
                "no_claims_extracted_rows": 0,
                "verification_error_rows": 0,
                "no_answer_rows": 0,
                "unknown_repository_rows": 0,
                "claims_total": 0,
                "supported": 0,
                "contradicted": 0,
                "insufficient_evidence": 0,
                "factual_errors": 0,
                "unsupported_aggregate": 0,
                "unsupported_not_contradicted": 0,
                "original_claims_total": 0,
                "original_claims_supported": 0,
                "original_claims_unsupported": 0,
                "claim_count_deltas": Counter(),
                "disagreements": 0,
                "original_claims_but_fresh_unavailable_rows": 0,
            },
        )
        bucket["rows"] += 1
        bucket["original_claims_total"] += result_row["original_claims_total"]
        bucket["original_claims_supported"] += result_row["original_claims_supported"]
        bucket["original_claims_unsupported"] += result_row["original_claims_unsupported"]
        if result_row["verification_status"] == "verified":
            bucket["verified_rows"] += 1
            for field in (
                "claims_total",
                "supported",
                "contradicted",
                "insufficient_evidence",
                "factual_errors",
                "unsupported_aggregate",
                "unsupported_not_contradicted",
            ):
                bucket[field] += int(result_row.get(field) or 0)
            bucket["claim_count_deltas"][result_row["claims_total"] - result_row["original_claims_total"]] += 1
            if (
                result_row["original_claims_total"] > 0
                and (
                    result_row["supported"] != result_row["original_claims_supported"]
                    or result_row["unsupported_aggregate"] != result_row["original_claims_unsupported"]
                )
            ):
                bucket["disagreements"] += 1
        elif result_row["verification_status"] == "no_claims_extracted":
            bucket["no_claims_extracted_rows"] += 1
            if result_row["original_claims_total"] > 0:
                bucket["original_claims_but_fresh_unavailable_rows"] += 1
        elif result_row["verification_status"] == "verification_error":
            bucket["verification_error_rows"] += 1
            if result_row["original_claims_total"] > 0:
                bucket["original_claims_but_fresh_unavailable_rows"] += 1
        elif result_row["verification_status"] == "no_answer":
            bucket["no_answer_rows"] += 1
            if result_row["original_claims_total"] > 0:
                bucket["original_claims_but_fresh_unavailable_rows"] += 1
        elif result_row["verification_status"] == "unknown_repository":
            bucket["unknown_repository_rows"] += 1
            if result_row["original_claims_total"] > 0:
                bucket["original_claims_but_fresh_unavailable_rows"] += 1

        output_rows.append(result_row)
        if index % 50 == 0 or index == len(rows):
            print(f"verified {index}/{len(rows)} rows", flush=True)

    elapsed_total = round(time.perf_counter() - started, 3)
    with jsonl_path.open("w", encoding="utf-8") as handle:
        for result_row in output_rows:
            handle.write(json.dumps(result_row, ensure_ascii=False, default=str) + "\n")

    summary = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "phase": "phase6.3",
        "source_experiment": "phase6.2",
        "source_rows": len(rows),
        "full_result_set": args.limit is None,
        "elapsed_seconds": elapsed_total,
        "method": {
            "answers_regenerated": False,
            "verifier": "app.services.claim_verification.verify_answer",
            "index": "pinned repository object IDs / indexed files",
            "verifier_classes": list(CLASSIFICATIONS),
            "unsupported_definition": "contradicted + insufficient_evidence (umbrella non-supported count)",
            "factual_errors_definition": "contradicted",
        },
        "totals": {
            "rows": len(rows),
            "verified_rows": sum(1 for r in output_rows if r["verification_status"] == "verified"),
            "no_claims_extracted_rows": sum(1 for r in output_rows if r["verification_status"] == "no_claims_extracted"),
            "verification_error_rows": sum(1 for r in output_rows if r["verification_status"] == "verification_error"),
            "no_answer_rows": sum(1 for r in output_rows if r["verification_status"] == "no_answer"),
            "unknown_repository_rows": sum(1 for r in output_rows if r["verification_status"] == "unknown_repository"),
            "claims_total": class_totals.get("claims_total", 0),
            "supported": class_totals.get("supported", 0),
            "contradicted": class_totals.get("contradicted", 0),
            "insufficient_evidence": class_totals.get("insufficient_evidence", 0),
            "factual_errors": class_totals.get("factual_errors", 0),
            "unsupported_aggregate": class_totals.get("unsupported_aggregate", 0),
            "unsupported_not_contradicted": class_totals.get("unsupported_not_contradicted", 0),
            "original_verification_absent_rows": original_absent,
            "original_vs_fresh_disagreements": disagreements,
            "original_claims_rows": original_claim_rows,
            "original_claims_but_fresh_disagreement_rows": disagreements,
            "original_claims_but_fresh_unavailable_rows": original_claims_but_fresh_unavailable,
        },
        "claim_count_deltas": {str(key): value for key, value in sorted(claim_count_deltas.items())},
        "by_suite_config_split": {
            f"{suite}|{config}|{split}": {
                key: (dict(value) if isinstance(value, Counter) else value)
                for key, value in bucket.items()
                if key != "claim_count_deltas"
            } | {"claim_count_deltas": {str(k): v for k, v in bucket["claim_count_deltas"].items()}}
            for (suite, config, split), bucket in sorted(by_suite_config_split.items())
        },
        "contradictions": contradictions[:200],
        "insufficient_evidence": insufficient[:200],
        "unavailable": unavailable[:500],
        "disagreement_details": disagreement_details[:200],
        "notes": [
            "The deterministic verifier has three classes; unsupported_aggregate is the umbrella non-supported count.",
            "Claims with no extracted claims or verification errors are unavailable, not zero hallucination.",
            "Evidence object_id/path/line/snippet values come from the pinned indexed revision.",
            "Original Phase 6.2 claims counts are compared when present; verified disagreements and rows that remain unavailable are reported separately, not overwritten.",
        ],
    }
    summary_path.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )

    lines = [
        "# Phase 6.3 Saved-Answer Claim Verification",
        "",
        f"- Source: Phase 6.2 full 900 rows (400 benchmark + 500 ablation).",
        f"- Verified rows: {summary['totals']['verified_rows']} / {len(rows)}",
        f"- No claims extracted: {summary['totals']['no_claims_extracted_rows']}",
        f"- Verification errors: {summary['totals']['verification_error_rows']}",
        f"- No answer: {summary['totals']['no_answer_rows']}",
        f"- Unknown repository: {summary['totals']['unknown_repository_rows']}",
        f"- Claims: {summary['totals']['claims_total']}",
        f"  - supported: {summary['totals']['supported']}",
        f"  - contradicted / factual errors: {summary['totals']['factual_errors']}",
        f"  - insufficient evidence: {summary['totals']['insufficient_evidence']}",
        f"  - unsupported aggregate (contradicted + insufficient): {summary['totals']['unsupported_aggregate']}",
        f"- Rows with no original Phase 6.2 claim counts: {summary['totals']['original_verification_absent_rows']}",
        f"- Original-vs-fresh claim-count disagreements (verified rows): {summary['totals']['original_vs_fresh_disagreements']}",
        f"- Rows with original claims but fresh unavailable: {summary['totals']['original_claims_but_fresh_unavailable_rows']}",
        f"- Rows with original claims and a fresh disagreement: {summary['totals']['original_claims_but_fresh_disagreement_rows']}",
        f"- Elapsed: {elapsed_total:.3f}s",
        "",
        "## By suite / config / split",
        "",
        "| Suite | Config | Split | Rows | Verified | No claims | Errors | Claims | Supported | Contradicted | Insufficient | Unsupported aggregate | Original claims | Disagreements |",
        "|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for (suite, config, split), bucket in sorted(by_suite_config_split.items()):
        lines.append(
            f"| {suite} | {config} | {split} | {bucket['rows']} | {bucket['verified_rows']} | "
            f"{bucket['no_claims_extracted_rows']} | {bucket['verification_error_rows'] + bucket['no_answer_rows'] + bucket['unknown_repository_rows']} | "
            f"{bucket['claims_total']} | {bucket['supported']} | {bucket['contradicted']} | {bucket['insufficient_evidence']} | "
            f"{bucket['unsupported_aggregate']} | {bucket['original_claims_total']} | {bucket['disagreements']} |"
        )
    lines.extend([
        "",
        "## Interpretation",
        "",
        "- `contradicted` is the factual-error class.",
        "- `insufficient_evidence` means the pinned indexed source did not provide enough static evidence; it includes behavioral claims that cannot be proven statically.",
        "- `unsupported_aggregate` is the umbrella non-supported count (contradicted + insufficient); it is not a fourth verifier class.",
        "- `no_claims_extracted` and verification errors are unavailable measurements, not zero hallucination.",
        "- Evidence includes the pinned object ID, path, line range, snippet, and match type from the indexed revision.",
        "",
        "## Original-vs-fresh disagreements / unavailable",
        "",
        "| Question | Config | Split | Status | Original total / supported / unsupported | Fresh total / supported / unsupported |",
        "|---|---|---|---:|---:|---:|",
    ])
    for item in disagreement_details:
        lines.append(
            f"| `{item['question_id']}` | `{item['architecture']}` | `{item['split']}` | "
            f"{item['status']} | {item['original_claims_total']} / {item['original_claims_supported']} / "
            f"{item['original_claims_unsupported']} | {item['fresh_claims_total']} / {item['fresh_supported']} / "
            f"{item['fresh_unsupported_aggregate']} |"
        )
    lines.extend([
        "",
        "## Top contradictions",
        "",
    ])
    for item in contradictions[:20]:
        lines.append(
            f"- `{item['question_id']}` / `{item['architecture']}` / `{item['claim_type']}`: "
            f"{item['claim_text'][:300]} — {item['reason'][:300]}"
        )
    lines.extend(["", "## Top insufficient evidence", ""])
    for item in insufficient[:20]:
        lines.append(
            f"- `{item['question_id']}` / `{item['architecture']}` / `{item['claim_type']}`: "
            f"{item['claim_text'][:300]} — {item['reason'][:300]}"
        )
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {jsonl_path}")
    print(f"wrote {summary_path}")
    print(f"wrote {report_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())