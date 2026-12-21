"""Run the 30-question preliminary subset across all nine configurations.

The full 100-question benchmark is untouched beyond this subset: rows already
present are reused, and only missing (question_id, configuration) pairs are
executed. Re-running this script is resumable and safe.
"""

from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from evaluation.ablations import ABLATIONS, run_ablations  # noqa: E402
from evaluation.benchmark import ARCHITECTURES, run_benchmark  # noqa: E402
from evaluation.dataset import load_questions  # noqa: E402

SELECTION_PATH = Path(__file__).resolve().parent / "preliminary_selection.json"
RESULTS_DIR = Path(__file__).resolve().parent / "results"
STATUS_PATH = RESULTS_DIR / "preliminary_run_status.json"


def _load_selection() -> dict:
    return json.loads(SELECTION_PATH.read_text(encoding="utf-8"))


def _valid_keys(rows: list[dict], config_key: str) -> set[tuple[str, str]]:
    keys: set[tuple[str, str]] = set()
    for row in rows:
        if row.get("error"):
            continue
        if not row.get("abstained") and not (row.get("answer") or "").strip():
            continue
        config = row.get(config_key)
        if config:
            keys.add((row["question_id"], config))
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


def _completeness(questions: list[dict], bench_rows: list[dict], ablation_rows: list[dict]) -> dict:
    bench_keys = _valid_keys(bench_rows, "architecture")
    ablation_keys = _valid_keys(ablation_rows, "variant")
    missing_bench = []
    missing_ablation = []
    for q in questions:
        for arch in ARCHITECTURES:
            if (q["id"], arch) not in bench_keys:
                missing_bench.append(f"{q['id']}/{arch}")
        for variant in ABLATIONS:
            if (q["id"], variant) not in ablation_keys:
                missing_ablation.append(f"{q['id']}/{variant}")
    return {
        "expected_benchmark_rows": len(questions) * len(ARCHITECTURES),
        "complete_benchmark_rows": len({(q["id"], a) for q in questions for a in ARCHITECTURES} & bench_keys),
        "missing_benchmark": missing_bench,
        "expected_ablation_rows": len(questions) * len(ABLATIONS),
        "complete_ablation_rows": len({(q["id"], v) for q in questions for v in ABLATIONS} & ablation_keys),
        "missing_ablation": missing_ablation,
    }


def main() -> int:
    selection = _load_selection()
    ids = selection["question_ids"]
    questions = {q["id"]: q for q in load_questions()}
    unknown = [qid for qid in ids if qid not in questions]
    if unknown:
        print(f"ERROR: unknown question IDs: {unknown}", file=sys.stderr)
        return 2
    if len(ids) != selection["n"]:
        print(f"ERROR: selection n={selection['n']} but {len(ids)} IDs", file=sys.stderr)
        return 2

    ordered = [questions[qid] for qid in ids]
    cats = Counter(q["category"] for q in ordered)
    repos = Counter(q["repo"] for q in ordered)
    print(f"Preliminary selection: {len(ids)} questions")
    print(f"  categories: {dict(sorted(cats.items()))}")
    print(f"  repos: {dict(repos)}")

    bench_rows = _load_jsonl(RESULTS_DIR / "benchmark.jsonl")
    ablation_rows = _load_jsonl(RESULTS_DIR / "ablations.jsonl")
    before = _completeness(ordered, bench_rows, ablation_rows)
    print(
        "Before: "
        f"benchmark {before['complete_benchmark_rows']}/{before['expected_benchmark_rows']} valid, "
        f"ablations {before['complete_ablation_rows']}/{before['expected_ablation_rows']} valid"
    )
    if before["missing_benchmark"] or before["missing_ablation"]:
        print(
            f"Missing: {len(before['missing_benchmark'])} benchmark pairs, "
            f"{len(before['missing_ablation'])} ablation pairs"
        )

    print("Running missing benchmark experiments (per-question repository routing)...", flush=True)
    bench_summary = run_benchmark(
        None, ARCHITECTURES, question_ids=set(ids)
    )
    print(f"  benchmark new rows: {bench_summary['new_rows']}", flush=True)

    print("Running missing ablation experiments...", flush=True)
    ablation_summary = run_ablations(None, question_ids=set(ids))
    print(f"  ablation new rows: {ablation_summary['new_rows']}", flush=True)

    bench_rows = _load_jsonl(RESULTS_DIR / "benchmark.jsonl")
    ablation_rows = _load_jsonl(RESULTS_DIR / "ablations.jsonl")
    after = _completeness(ordered, bench_rows, ablation_rows)
    status = {
        "label": selection["label"],
        "n": len(ids),
        "complete": not after["missing_benchmark"] and not after["missing_ablation"],
        "benchmark": {
            "expected_rows": after["expected_benchmark_rows"],
            "complete_rows": after["complete_benchmark_rows"],
            "missing": after["missing_benchmark"],
        },
        "ablations": {
            "expected_rows": after["expected_ablation_rows"],
            "complete_rows": after["complete_ablation_rows"],
            "missing": after["missing_ablation"],
        },
        "new_rows_this_run": {
            "benchmark": bench_summary["new_rows"],
            "ablations": ablation_summary["new_rows"],
        },
    }
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    STATUS_PATH.write_text(json.dumps(status, indent=2), encoding="utf-8")
    print(
        f"After: benchmark {after['complete_benchmark_rows']}/{after['expected_benchmark_rows']}, "
        f"ablations {after['complete_ablation_rows']}/{after['expected_ablation_rows']}"
    )
    if after["missing_benchmark"] or after["missing_ablation"]:
        print(
            f"Still missing: {len(after['missing_benchmark'])} benchmark pairs, "
            f"{len(after['missing_ablation'])} ablation pairs",
            file=sys.stderr,
        )
        return 1
    print("Preliminary 30x9 subset complete; full 100-question benchmark remains resumable.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())