"""Run the improved implementation on the 30-question preliminary subset.

Before results remain in evaluation/results/benchmark.jsonl and
ablations.jsonl. This runner writes only to evaluation/results/phase6.1/after/
and refuses to run if the live index no longer matches the frozen manifest.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from evaluation.ablations import ABLATIONS, run_ablations  # noqa: E402
from evaluation.benchmark import ARCHITECTURES, run_benchmark  # noqa: E402
from evaluation.dataset import load_questions  # noqa: E402

SELECTION_PATH = ROOT / "evaluation" / "preliminary_selection.json"
FROZEN_MANIFEST = ROOT / "evaluation" / "results" / "phase6.1" / "index_frozen_manifest.json"
LIVE_DB = ROOT / "workspace" / "codeforge.db"
AFTER_DIR = ROOT / "evaluation" / "results" / "phase6.1" / "after"

PILOT_IDS = [
    "cu-001",
    "cu-002",
    "da-001",
    "db-002",
    "mf-001",
    "mf-002",
    "am-001",
    "nx-001",
    "nx-002",
    "nx-003",
    "cu-cf-001",
    "nx-cf-001",
]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _valid_keys(rows: list[dict], config_key: str) -> set[tuple[str, str]]:
    keys = set()
    for row in rows:
        if row.get("error"):
            continue
        if not row.get("abstained") and not (row.get("answer") or "").strip():
            continue
        keys.add((row["question_id"], row[config_key]))
    return keys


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


def _check_frozen(allow_drift: bool) -> dict:
    manifest = json.loads(FROZEN_MANIFEST.read_text(encoding="utf-8"))
    live_hash = sha256(LIVE_DB)
    frozen_hash = sha256(Path(manifest["frozen_database"]))
    ok = live_hash == manifest["source_sha256"] and frozen_hash == manifest["frozen_sha256"]
    if not ok and not allow_drift:
        raise SystemExit(
            "Frozen index mismatch: live database does not match the frozen "
            f"manifest (live={live_hash}, frozen_source={manifest['source_sha256']}, "
            f"frozen_copy={frozen_hash}). Re-freeze or pass --allow-index-drift."
        )
    return {
        "ok": ok,
        "live_sha256": live_hash,
        "frozen_source_sha256": manifest["source_sha256"],
        "frozen_copy_sha256": frozen_hash,
        "frozen_manifest": str(FROZEN_MANIFEST.relative_to(ROOT)),
        "allow_drift": allow_drift,
    }


def _completeness(ids: list[str], bench_rows: list[dict], ablation_rows: list[dict]) -> dict:
    bench_keys = _valid_keys(bench_rows, "architecture")
    ablation_keys = _valid_keys(ablation_rows, "variant")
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
        "benchmark": {
            "expected_rows": len(ids) * len(ARCHITECTURES),
            "complete_rows": len({(qid, arch) for qid in ids for arch in ARCHITECTURES} & bench_keys),
            "missing_pairs": missing_bench,
        },
        "ablations": {
            "expected_rows": len(ids) * len(ABLATIONS),
            "complete_rows": len({(qid, variant) for qid in ids for variant in ABLATIONS} & ablation_keys),
            "missing_pairs": missing_ablation,
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--question-ids", default=None,
                        help="comma-separated question IDs (default: all 30 preliminary)")
    parser.add_argument("--pilot", action="store_true",
                        help="run the 12-question development pilot subset")
    parser.add_argument("--results-dir", default=str(AFTER_DIR))
    parser.add_argument("--allow-index-drift", action="store_true")
    args = parser.parse_args()

    selection = json.loads(SELECTION_PATH.read_text(encoding="utf-8"))
    all_ids = selection["question_ids"]
    if args.pilot:
        ids = [qid for qid in PILOT_IDS if qid in all_ids]
    elif args.question_ids:
        ids = [item.strip() for item in args.question_ids.split(",") if item.strip()]
    else:
        ids = all_ids
    questions = {q["id"]: q for q in load_questions()}
    unknown = [qid for qid in ids if qid not in questions]
    if unknown:
        raise SystemExit(f"Unknown question IDs: {unknown}")

    after_dir = Path(args.results_dir)
    after_dir.mkdir(parents=True, exist_ok=True)
    bench_path = after_dir / "benchmark.jsonl"
    ablation_path = after_dir / "ablations.jsonl"
    frozen = _check_frozen(args.allow_index_drift)

    print(f"After-run mode: {'pilot' if args.pilot else 'full 30'} ({len(ids)} questions)")
    print(f"Benchmark results: {bench_path}")
    print(f"Ablation results: {ablation_path}")
    print(f"Frozen index: {frozen['frozen_manifest']} (live matches: {frozen['ok']})")

    bench_summary = run_benchmark(
        None,
        ARCHITECTURES,
        question_ids=set(ids),
        results_jsonl=bench_path,
    )
    ablation_summary = run_ablations(
        None,
        question_ids=set(ids),
        results_jsonl=ablation_path,
    )

    bench_rows = _load_jsonl(bench_path)
    ablation_rows = _load_jsonl(ablation_path)
    completeness = _completeness(ids, bench_rows, ablation_rows)
    status = {
        "label": "PRELIMINARY_AFTER",
        "mode": "pilot" if args.pilot else "full30",
        "n_questions": len(ids),
        "question_ids": ids,
        "new_rows_this_run": {
            "benchmark": bench_summary["new_rows"],
            "ablations": ablation_summary["new_rows"],
        },
        "completeness": completeness,
        "complete": not completeness["benchmark"]["missing_pairs"]
        and not completeness["ablations"]["missing_pairs"],
        "frozen_index": frozen,
        "results": {
            "benchmark_jsonl": str(bench_path.relative_to(ROOT)),
            "ablations_jsonl": str(ablation_path.relative_to(ROOT)),
        },
        "before_results_preserved": [
            "evaluation/results/benchmark.jsonl",
            "evaluation/results/ablations.jsonl",
        ],
    }
    status_path = after_dir / "run_status.json"
    status_path.write_text(json.dumps(status, indent=2), encoding="utf-8")
    print(json.dumps({k: status[k] for k in ("mode", "n_questions", "new_rows_this_run", "complete")}, indent=2))
    if not status["complete"]:
        print("Missing after-run pairs:", file=sys.stderr)
        print(completeness["benchmark"]["missing_pairs"][:20], file=sys.stderr)
        print(completeness["ablations"]["missing_pairs"][:20], file=sys.stderr)
        return 1
    print("After-run subset complete.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())