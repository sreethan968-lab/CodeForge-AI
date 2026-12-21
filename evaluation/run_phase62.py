"""Run Phase 6.2 experiments with resumable progress, pause/resume, and provenance.

The runner writes to a versioned experiment directory (default
evaluation/results/phase6.2), uses the frozen index manifest, applies versioned
dataset corrections when requested, and appends one row per pair immediately.
It writes run_status.json after every row with completion, throughput, and ETA.

A lock file prevents concurrent inference. A pause file requests a graceful
stop between rows; removing it resumes. Errored rows are recorded in errors.jsonl
and retried on the next run.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from evaluation.ablations import (  # noqa: E402
    ABLATIONS,
    _run_variant,
)
from evaluation.benchmark import (  # noqa: E402
    ARCHITECTURES,
    _score_row,
    run_architecture,
)
from evaluation.dataset import (  # noqa: E402
    get_dataset_metadata,
    load_questions,
)
from app.services.embedding_indexer import list_embeddings  # noqa: E402
from app.services.file_storage import list_files  # noqa: E402
from app.services.repository_service import WORKSPACE  # noqa: E402
from app.core.config import settings  # noqa: E402

SPLITS_PATH = ROOT / "evaluation" / "splits.json"


def _load_splits() -> dict[str, Any]:
    if not SPLITS_PATH.exists():
        return {"development": [], "held_out": []}
    return json.loads(SPLITS_PATH.read_text(encoding="utf-8"))


SPLITS = _load_splits()
SPLIT_BY_ID = {
    qid: "held_out" for qid in SPLITS.get("held_out", [])
}
for qid in SPLITS.get("development", []):
    SPLIT_BY_ID.setdefault(qid, "development")

PHASE6_1_MANIFEST = ROOT / "evaluation" / "results" / "phase6.1" / "index_frozen_manifest.json"
DEFAULT_RESULTS = ROOT / "evaluation" / "results" / "phase6.2"
CORRECTIONS_VERSION = get_dataset_metadata().get("correction_version", "0.0.0")

PILOT_IDS = [
    "cu-001",
    "cu-002",
    "cu-005",
    "da-001",
    "db-002",
    "mf-001",
    "mf-002",
    "am-001",
    "am-003",
    "nx-001",
    "nx-cf-001",
    "cu-cf-001",
]


def _utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _sha256(path: Path) -> str:
    import hashlib

    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_jsonl(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    rows: list[dict[str, Any]] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def _write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_text(json.dumps(payload, indent=2, default=str), encoding="utf-8")
    temporary.replace(path)


def _valid_keys(
    rows: list[dict[str, Any]],
    config_key: str,
    experiment_version: str | None = None,
) -> set[tuple[str, str]]:
    keys: set[tuple[str, str]] = set()
    for row in rows:
        if experiment_version and row.get("experiment_version") != experiment_version:
            continue
        if row.get("error"):
            continue
        if not row.get("abstained") and not (row.get("answer") or "").strip():
            continue
        keys.add((row["question_id"], row[config_key]))
    return keys


def _process_exists(pid: int) -> bool:
    try:
        result = subprocess.run(
            ["tasklist", "/FI", f"PID eq {pid}", "/NH"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        return str(pid) in result.stdout
    except (OSError, subprocess.SubprocessError):
        return False


def _check_lock(lock_path: Path) -> dict[str, Any] | None:
    if not lock_path.exists():
        return None
    try:
        lock = json.loads(lock_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None
    pid = int(lock.get("pid") or 0)
    if pid and _process_exists(pid):
        return lock
    lock_path.unlink(missing_ok=True)
    return None


def _write_lock(lock_path: Path, payload: dict[str, Any]) -> None:
    _write_json_atomic(lock_path, payload)


def _check_frozen(allow_drift: bool) -> dict[str, Any]:
    if not PHASE6_1_MANIFEST.exists():
        raise SystemExit(f"Frozen manifest not found: {PHASE6_1_MANIFEST}")
    manifest = json.loads(PHASE6_1_MANIFEST.read_text(encoding="utf-8"))
    live_db = ROOT / "workspace" / "codeforge.db"
    frozen_db = ROOT / manifest["frozen_database"]
    live_hash = _sha256(live_db)
    frozen_hash = _sha256(frozen_db)
    ok = (
        live_hash == manifest["source_sha256"]
        and frozen_hash == manifest["frozen_sha256"]
    )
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
        "frozen_manifest": str(PHASE6_1_MANIFEST.relative_to(ROOT)),
        "allow_drift": allow_drift,
    }


def _git_commit() -> str | None:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True, timeout=5
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def _index_summary() -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for repository_id in ("e3cb8f5e78934ac38940244bf0d4020f", "44fb5f7198a247dc9795d26b993f7765"):
        try:
            summary[repository_id] = len(list_embeddings(repository_id))
        except Exception:
            summary[repository_id] = None
    return summary


def _build_evidence(result: dict[str, Any], question: dict[str, Any]) -> dict[str, Any]:
    citations = result.get("citations") or []
    full_citations: list[dict[str, Any]] = []
    for citation in citations:
        if isinstance(citation, dict):
            full_citations.append(citation)
        elif hasattr(citation, "model_dump"):
            full_citations.append(citation.model_dump())
        else:
            full_citations.append(
                {
                    "path": getattr(citation, "path", None),
                    "object_id": getattr(citation, "object_id", None),
                    "language": getattr(citation, "language", None),
                    "start_line": getattr(citation, "start_line", None),
                    "end_line": getattr(citation, "end_line", None),
                    "snippet": getattr(citation, "snippet", ""),
                }
            )
    trace = result.get("retrieval_trace")
    if not trace:
        trace = [
            {
                "step": "retrieve",
                "trigger": "initial",
                "query": question["question"],
                "retrieval_mode": result.get("retrieval_mode"),
                "citation_count": len(full_citations),
                "retry_count": int(result.get("retry_count") or 0),
            }
        ]
    return {
        "retrieval_mode": result.get("retrieval_mode"),
        "citations": full_citations,
        "retrieval_trace": trace,
        "evidence_assessment": result.get("evidence_assessment"),
        "quality": result.get("quality"),
        "retry_count": int(result.get("retry_count") or 0),
        "context_chars": result.get("context_chars"),
    }


def _append_row(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(row, default=str) + "\n")


def _status(
    *,
    experiment_version: str,
    suite: str,
    ids: list[str],
    configs: list[str],
    results: dict[str, Path],
    completed: int,
    expected: int,
    started: float,
    started_at: str,
    index_summary: dict[str, Any],
    state: str,
    current_pair: str | None,
    frozen: dict[str, Any],
    lock_path: Path,
    pause_file: Path,
    new_rows: int,
    error_rows: int,
) -> dict[str, Any]:
    elapsed = max(0.0, time.time() - started)
    rpm = completed / (elapsed / 60.0) if elapsed > 0 else 0.0
    remaining = max(0, expected - completed)
    eta = round(remaining / rpm * 60.0, 1) if rpm > 0 else None
    return {
        "label": "PHASE6_2_EXPERIMENT",
        "experiment_version": experiment_version,
        "suite": suite,
        "state": state,
        "complete": state == "complete",
        "n_questions": len(ids),
        "question_ids": ids,
        "configs": configs,
        "expected_pairs": expected,
        "completed_pairs": completed,
        "remaining_pairs": remaining,
        "percent_complete": round(completed / expected, 6) if expected else 0.0,
        "elapsed_seconds": round(elapsed, 1),
        "rows_per_minute": round(rpm, 3),
        "eta_seconds": eta,
        "current_pair": current_pair,
        "new_rows_this_run": new_rows,
        "error_rows_this_run": error_rows,
        "started_at": started_at,
        "updated_at": _utc(),
        "dataset_correction_version": CORRECTIONS_VERSION,
        "split_counts": {
            "development": sum(1 for qid in ids if SPLIT_BY_ID.get(qid) == "development"),
            "held_out": sum(1 for qid in ids if SPLIT_BY_ID.get(qid) == "held_out"),
        },
        "frozen_index": frozen,
        "lock": str(lock_path.relative_to(ROOT)) if lock_path.exists() else None,
        "pause_file": str(pause_file.relative_to(ROOT)) if pause_file.exists() else None,
        "results": {name: str(path.relative_to(ROOT)) for name, path in results.items()},
        "model": {
            "provider": settings.llm_provider,
            "model": settings.llm_model,
            "embedding_provider": settings.embedding_provider,
            "embedding_model": settings.embedding_model,
        },
        "index": index_summary,
        "git_commit": _git_commit(),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pilot", action="store_true", help="run the 12-question development pilot")
    parser.add_argument("--question-ids", default=None, help="comma-separated question IDs")
    parser.add_argument("--all", action="store_true", help="run all 100 questions")
    parser.add_argument("--suite", choices=["both", "benchmark", "ablations"], default="both")
    parser.add_argument("--results-dir", default=str(DEFAULT_RESULTS))
    parser.add_argument("--experiment-version", default="phase6.2")
    parser.add_argument("--pause-file", default=None, help="pause control file path")
    parser.add_argument("--allow-index-drift", action="store_true")
    parser.add_argument("--no-lock", action="store_true", help="allow concurrent runs (not recommended)")
    args = parser.parse_args()

    if args.pilot and args.all:
        parser.error("--pilot and --all are mutually exclusive")
    if args.pilot:
        ids = [qid for qid in PILOT_IDS if qid in {q["id"] for q in load_questions(apply_corrections=True)}]
    elif args.question_ids:
        ids = [item.strip() for item in args.question_ids.split(",") if item.strip()]
    elif args.all:
        ids = [q["id"] for q in load_questions(apply_corrections=True)]
    else:
        parser.error("specify --pilot, --question-ids, or --all")

    questions = {q["id"]: q for q in load_questions(apply_corrections=True)}
    unknown = [qid for qid in ids if qid not in questions]
    if unknown:
        raise SystemExit(f"Unknown question IDs: {unknown}")

    results_dir = Path(args.results_dir)
    if not results_dir.is_absolute():
        results_dir = ROOT / results_dir
    results_dir = results_dir.resolve()
    results_dir.mkdir(parents=True, exist_ok=True)
    benchmark_path = results_dir / "benchmark.jsonl"
    ablation_path = results_dir / "ablations.jsonl"
    errors_path = results_dir / "errors.jsonl"
    status_path = results_dir / "run_status.json"
    lock_path = results_dir / ".run.lock"
    pause_file = (
        Path(args.pause_file).resolve()
        if args.pause_file
        else results_dir / "pause.flag"
    )

    suite = args.suite
    configs = (
        list(ARCHITECTURES) + list(ABLATIONS)
        if suite == "both"
        else list(ARCHITECTURES)
        if suite == "benchmark"
        else list(ABLATIONS)
    )
    results = {
        "benchmark": benchmark_path,
        "ablations": ablation_path,
    }

    frozen = _check_frozen(args.allow_index_drift)
    if not args.no_lock:
        existing = _check_lock(lock_path)
        if existing:
            raise SystemExit(
                "Another Phase 6.2 runner holds the inference lock: "
                f"pid={existing.get('pid')} experiment={existing.get('experiment_version')}. "
                "Wait for it to finish or remove a stale lock manually."
            )
        _write_lock(
            lock_path,
            {
                "pid": os.getpid(),
                "experiment_version": args.experiment_version,
                "started_at": _utc(),
                "results_dir": str(results_dir.relative_to(ROOT)),
            },
        )

    started = time.time()
    started_at = _utc()
    index_summary = _index_summary()
    bench_rows = _load_jsonl(benchmark_path) if suite in {"both", "benchmark"} else []
    ablation_rows = _load_jsonl(ablation_path) if suite in {"both", "ablations"} else []
    bench_done = (
        _valid_keys(bench_rows, "architecture", args.experiment_version)
        if bench_rows
        else set()
    )
    ablation_done = (
        _valid_keys(
            [
                {**row, "variant": row.get("variant") or row.get("architecture")}
                for row in ablation_rows
            ],
            "variant",
            args.experiment_version,
        )
        if ablation_rows
        else set()
    )

    suite_configs: list[tuple[str, str]] = []
    if suite in {"both", "benchmark"}:
        suite_configs.extend(("benchmark", arch) for arch in ARCHITECTURES)
    if suite in {"both", "ablations"}:
        suite_configs.extend(("ablations", variant) for variant in ABLATIONS)
    configs = [config for _, config in suite_configs]
    expected_pairs_list = [
        (qid, suite_name, config)
        for qid in ids
        for suite_name, config in suite_configs
    ]
    expected = len(expected_pairs_list)
    completed = sum(
        1
        for qid, suite_name, config in expected_pairs_list
        if (qid, config)
        in (bench_done if suite_name == "benchmark" else ablation_done)
    )

    manifest = {
        "experiment_version": args.experiment_version,
        "suite": suite,
        "question_ids": ids,
        "configs": configs,
        "expected_pairs": expected,
        "dataset_correction_version": CORRECTIONS_VERSION,
        "split_counts": {
            "development": sum(1 for qid in ids if SPLIT_BY_ID.get(qid) == "development"),
            "held_out": sum(1 for qid in ids if SPLIT_BY_ID.get(qid) == "held_out"),
        },
        "held_out_question_ids": SPLITS.get("held_out", []),
        "frozen_index": frozen,
        "model": {
            "provider": settings.llm_provider,
            "model": settings.llm_model,
            "embedding_provider": settings.embedding_provider,
            "embedding_model": settings.embedding_model,
        },
        "index": index_summary,
        "git_commit": _git_commit(),
        "created_at": started_at,
        "runner": "evaluation/run_phase62.py",
        "notes": [
            "Rows are appended per (question_id, configuration) and skipped when valid for this experiment version.",
            "The pause file requests a graceful stop between rows; removing it resumes.",
            "Errored pairs are recorded in errors.jsonl and retried on the next run.",
        ],
    }
    _write_json_atomic(results_dir / "manifest.json", manifest)
    current_pair: str | None = None
    new_rows = 0
    error_rows = 0

    def build_status(state: str) -> dict[str, Any]:
        return _status(
            experiment_version=args.experiment_version,
            suite=suite,
            ids=ids,
            configs=configs,
            results=results,
            completed=completed,
            expected=expected,
            started=started,
            started_at=started_at,
            index_summary=index_summary,
            state=state,
            current_pair=current_pair,
            frozen=frozen,
            lock_path=lock_path,
            pause_file=pause_file,
            new_rows=new_rows,
            error_rows=error_rows,
        )

    _write_json_atomic(status_path, build_status("running"))
    print(
        f"Phase 6.2 {args.experiment_version}: {len(ids)} questions, {len(configs)} configs, "
        f"{expected} expected pairs; {completed} already complete; frozen match={frozen['ok']}"
    )

    try:
        for qid in ids:
            question = questions[qid]
            repo_id = (
                "e3cb8f5e78934ac38940244bf0d4020f"
                if question["repo"] == "fastapi"
                else "44fb5f7198a247dc9795d26b993f7765"
            )
            repository_path = WORKSPACE / repo_id
            files = list_files(repo_id)
            for suite_name, config in suite_configs:
                pair = f"{qid}/{config}"
                current_pair = pair
                results_path = (
                    benchmark_path if suite_name == "benchmark" else ablation_path
                )
                done = bench_done if suite_name == "benchmark" else ablation_done
                if (qid, config) in done:
                    continue

                # Graceful pause between rows.
                while pause_file.exists():
                    _write_json_atomic(status_path, build_status("paused"))
                    print(f"Paused at {pair}; remove {pause_file} to resume.", flush=True)
                    time.sleep(5)
                _write_json_atomic(status_path, build_status("running"))

                try:
                    if suite_name == "benchmark":
                        raw = run_architecture(config, question, repo_id, repository_path, files)
                    else:
                        raw = _run_variant(config, question, repo_id, repository_path, files)
                    row = _score_row(raw, question)
                    row["question"] = question["question"]
                    row["expected_answer"] = question["expected_answer"]
                    row["abstain_expected"] = question["abstain_expected"]
                    row["experiment_version"] = args.experiment_version
                    row["dataset_correction_version"] = CORRECTIONS_VERSION
                    row["correction_id"] = question.get("correction_id")
                    row["split"] = SPLIT_BY_ID.get(qid, "development")
                    row["question_original"] = (
                        question.get("original", {}).get("question")
                        if question.get("original")
                        else None
                    )
                    row["evidence"] = _build_evidence(raw, question)
                    row["timestamp"] = _utc()
                    _append_row(results_path, row)
                    done.add((qid, config))
                    completed += 1
                    new_rows += 1
                except Exception as exc:
                    error_rows += 1
                    error_row = {
                        "timestamp": _utc(),
                        "experiment_version": args.experiment_version,
                        "question_id": qid,
                        "config": config,
                        "suite": suite_name,
                        "error": f"{type(exc).__name__}: {exc}",
                    }
                    _append_row(errors_path, error_row)
                    print(f"ERROR {pair}: {error_row['error']}", file=sys.stderr, flush=True)
                _write_json_atomic(status_path, build_status("running"))

        _write_json_atomic(status_path, build_status("complete"))
        print(
            f"Complete: {completed}/{expected} pairs in {time.time() - started:.1f}s "
            f"({new_rows} new rows, {error_rows} errors)."
        )
        return 0 if error_rows == 0 else 2
    finally:
        if not args.no_lock:
            lock_path.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main())