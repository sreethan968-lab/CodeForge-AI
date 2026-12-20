"""Build architecture-specific Phase 6.3 claim-verification comparisons.

This uses the same fresh saved-answer verification artifact for every
architecture: deterministic claim extraction against the frozen index, with
supported/contradicted/insufficient_evidence classifications. No human answer
correctness is inferred and no automated score is written as a rubric.
"""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = REPO_ROOT / "evaluation" / "results" / "phase63"
SOURCE = RESULTS_DIR / "saved_answer_claim_verification.jsonl"
JSON_OUT = RESULTS_DIR / "architecture_comparison.json"
MARKDOWN_OUT = RESULTS_DIR / "ARCHITECTURE_COMPARISON.md"


def _rate(numerator: int, denominator: int) -> float | None:
    return round(numerator / denominator, 6) if denominator else None


def _aggregate(rows: list[dict[str, Any]]) -> dict[str, Any]:
    claims_total = sum(int(row.get("claims_total") or 0) for row in rows)
    supported = sum(int(row.get("supported") or 0) for row in rows)
    contradicted = sum(int(row.get("contradicted") or 0) for row in rows)
    insufficient = sum(int(row.get("insufficient_evidence") or 0) for row in rows)
    factual_errors = sum(int(row.get("factual_errors") or 0) for row in rows)
    unsupported_aggregate = sum(int(row.get("unsupported_aggregate") or 0) for row in rows)
    unsupported_not_contradicted = sum(
        int(row.get("unsupported_not_contradicted") or 0) for row in rows
    )
    return {
        "rows": len(rows),
        "verified_rows": sum(
            1 for row in rows if row.get("verification_status") == "verified"
        ),
        "no_claims_extracted_rows": sum(
            1
            for row in rows
            if row.get("verification_status") == "no_claims_extracted"
        ),
        "verification_error_rows": sum(
            1
            for row in rows
            if row.get("verification_status") == "verification_error"
        ),
        "no_answer_rows": sum(
            1 for row in rows if row.get("verification_status") == "no_answer"
        ),
        "unknown_repository_rows": sum(
            1
            for row in rows
            if row.get("verification_status") == "unknown_repository"
        ),
        "claims_total": claims_total,
        "supported": supported,
        "contradicted": contradicted,
        "insufficient_evidence": insufficient,
        "factual_errors": factual_errors,
        "unsupported_aggregate": unsupported_aggregate,
        "unsupported_not_contradicted": unsupported_not_contradicted,
        "unsupported_rate": _rate(unsupported_aggregate, claims_total),
        "contradicted_rate": _rate(contradicted, claims_total),
        "insufficient_rate": _rate(insufficient, claims_total),
        "unsupported_not_contradicted_rate": _rate(
            unsupported_not_contradicted, claims_total
        ),
    }


def _group(
    rows: list[dict[str, Any]], key: str
) -> list[dict[str, Any]]:
    buckets: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        buckets[str(row.get(key) or "unknown")].append(row)
    result = []
    for name in sorted(buckets):
        item = _aggregate(buckets[name])
        item[key] = name
        result.append(item)
    return result


def _markdown(
    by_architecture: list[dict[str, Any]],
    by_suite_config_split: list[dict[str, Any]],
) -> str:
    lines = [
        "# Phase 6.3 Architecture-Specific Claim Verification",
        "",
        "Generated from the same fresh saved-answer verification artifact used for",
        "every architecture. Rates are unsupported/contradicted/insufficient claims",
        "divided by claims extracted for that architecture. Rows with no extracted",
        "claims and verification errors are counted separately and are not treated",
        "as zero unsupported claims.",
        "",
        "| Architecture | Rows | Verified | No claims | Claims | Supported | Contradicted | Insufficient | Unsupported aggregate | Unsupported rate | Not contradicted |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for item in by_architecture:
        lines.append(
            "| {architecture} | {rows} | {verified_rows} | {no_claims_extracted_rows} | "
            "{claims_total} | {supported} | {contradicted} | {insufficient_evidence} | "
            "{unsupported_aggregate} | {unsupported_rate} | {unsupported_not_contradicted_rate} |".format(
                **item
            )
        )
    lines.extend(
        [
            "",
            "The table is automated claim verification, not human answer correctness.",
            "No human rubric is inferred from these counts.",
            "",
            "## Suite / configuration / split detail",
            "",
            "| Suite | Architecture | Split | Rows | Verified | No claims | Claims | Contradicted | Insufficient | Unsupported aggregate | Unsupported rate |",
            "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for item in by_suite_config_split:
        lines.append(
            "| {suite} | {architecture} | {split} | {rows} | {verified_rows} | "
            "{no_claims_extracted_rows} | {claims_total} | {contradicted} | "
            "{insufficient_evidence} | {unsupported_aggregate} | {unsupported_rate} |".format(
                **item
            )
        )
    lines.append("")
    return "\n".join(lines)


def main() -> None:
    rows = [
        json.loads(line)
        for line in SOURCE.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    by_architecture = _group(rows, "architecture")
    detailed: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in rows:
        key = "|".join(
            str(row.get(field) or "unknown")
            for field in ("suite", "architecture", "split")
        )
        detailed[key].append(row)
    by_suite_config_split = []
    for key in sorted(detailed):
        item = _aggregate(detailed[key])
        suite, architecture, split = key.split("|", 2)
        item.update(
            {
                "suite": suite,
                "architecture": architecture,
                "split": split,
                "key": key,
            }
        )
        by_suite_config_split.append(item)

    totals = _aggregate(rows)
    payload = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "phase": "phase6.3",
        "source": str(SOURCE.relative_to(REPO_ROOT)),
        "method": {
            "verification": "fresh deterministic claim verification of saved Phase 6.2 answers",
            "index": "frozen Phase 6.1 index",
            "rate": "unsupported_aggregate / claims_total for rows with claims",
            "no_claims": "counted separately; not zero unsupported",
            "human_correctness": "not measured; no rubric is inferred",
        },
        "totals": totals,
        "by_architecture": by_architecture,
        "by_suite_config_split": by_suite_config_split,
        "notes": [
            "All eight architecture values are included using the same verification pass;",
            "llm_only contributes two suite/config pairs, so its row count is 200.",
            "llm_only and other no-citation configurations can still have verifiable path/symbol claims; citation coverage is separate.",
            "The comparison is descriptive and does not estimate human answer accuracy.",
        ],
    }
    JSON_OUT.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    MARKDOWN_OUT.write_text(
        _markdown(by_architecture, by_suite_config_split),
        encoding="utf-8",
    )
    print(f"wrote {JSON_OUT.relative_to(REPO_ROOT)}")
    print(f"wrote {MARKDOWN_OUT.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()