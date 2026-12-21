"""Reindex repository embeddings source-first with batched Ollama calls.

The indexer is resumable: existing chunk keys are skipped and progress is
committed per batch. By default it fills every missing chunk, prioritizing
source files before documentation/configuration. A consistent pre-reindex
SQLite snapshot is taken unless --skip-backup is passed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

import sys

sys.path.insert(0, ".")

from app.core.config import settings
from app.core.database import get_connection
from app.services.ai_provider import generate_embeddings
from app.services.embedding_indexer import chunk_content
from app.services.file_reader import read_file_content
from app.services.file_storage import list_files
from app.services.repository_service import WORKSPACE

REPO_IDS = {
    "fastapi": "e3cb8f5e78934ac38940244bf0d4020f",
    "codeforge_ai": "44fb5f7198a247dc9795d26b993f7765",
}

SOURCE_EXTENSIONS = {
    ".c", ".h", ".cc", ".cpp", ".cxx", ".cs", ".go", ".java", ".js",
    ".jsx", ".kt", ".php", ".py", ".rb", ".rs", ".scala", ".sh",
    ".swift", ".ts", ".tsx", ".css",
}

RESULTS_DIR = Path("evaluation/results/phase6.1")
WORKSPACE_DIR = Path("workspace")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def normalize(vector: list[float]) -> tuple[list[float], float]:
    norm = sum(value * value for value in vector) ** 0.5
    if norm == 0:
        raise ValueError("Cannot normalize a zero embedding.")
    return [value / norm for value in vector], norm


def backup_database(repo_id: str) -> tuple[Path, str]:
    WORKSPACE_DIR.mkdir(parents=True, exist_ok=True)
    target = WORKSPACE_DIR / f"codeforge_pre_reindex_{repo_id[:12]}.db"
    if target.exists():
        return target, sha256(target)
    source = sqlite3.connect("workspace/codeforge.db")
    destination = sqlite3.connect(target)
    try:
        source.backup(destination)
    finally:
        destination.close()
        source.close()
    return target, sha256(target)


def counts(repo_id: str) -> dict[str, int]:
    with get_connection() as connection:
        return {
            "files": connection.execute(
                "SELECT COUNT(*) FROM repository_files WHERE repository_id=?",
                (repo_id,),
            ).fetchone()[0],
            "search_documents": connection.execute(
                "SELECT COUNT(*) FROM repository_search_documents WHERE repository_id=?",
                (repo_id,),
            ).fetchone()[0],
            "embeddings": connection.execute(
                "SELECT COUNT(*) FROM repository_embeddings "
                "WHERE repository_id=? AND provider=? AND model=?",
                (repo_id, settings.embedding_provider, settings.embedding_model),
            ).fetchone()[0],
            "symbols": connection.execute(
                "SELECT COUNT(*) FROM repository_symbols WHERE repository_id=?",
                (repo_id,),
            ).fetchone()[0],
        }


def prioritized(files: list, source_only: bool) -> list:
    def key(file):
        source = Path(file.path).suffix.lower() in SOURCE_EXTENSIONS
        return (0 if source else 1, file.path)

    return sorted(files, key=key)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo", required=True, choices=sorted(REPO_IDS))
    parser.add_argument("--batch-size", type=int, default=128)
    parser.add_argument(
        "--scope",
        choices=["all", "source-only"],
        default="all",
        help="Fill all missing chunks or stop after source files.",
    )
    parser.add_argument("--skip-backup", action="store_true")
    parser.add_argument(
        "--manifest",
        default=None,
        help="Output manifest path (default: evaluation/results/phase6.1/reindex_<repo>.json)",
    )
    args = parser.parse_args()

    repo_id = REPO_IDS[args.repo]
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    manifest_path = Path(
        args.manifest
        if args.manifest
        else RESULTS_DIR / f"reindex_{args.repo}.json"
    )

    before_counts = counts(repo_id)
    backup_path = backup_hash = None
    if not args.skip_backup:
        backup_path, backup_hash = backup_database(repo_id)

    files = list_files(repo_id)
    files = prioritized(files, args.scope == "source-only")
    with get_connection() as connection:
        existing = {
            (row["path"], row["object_id"], row["start_line"], row["end_line"])
            for row in connection.execute(
                "SELECT path, object_id, start_line, end_line "
                "FROM repository_embeddings "
                "WHERE repository_id=? AND provider=? AND model=?",
                (repo_id, settings.embedding_provider, settings.embedding_model),
            ).fetchall()
        }
        stored_row = connection.execute(
            "SELECT dimensions FROM repository_embeddings "
            "WHERE repository_id=? AND provider=? AND model=? LIMIT 1",
            (repo_id, settings.embedding_provider, settings.embedding_model),
        ).fetchone()
    stored_dimensions = int(stored_row["dimensions"]) if stored_row else None

    pending: list[tuple[str, str, int, int, str]] = []
    all_keys: set[tuple[str, str, int, int]] = set()
    inserted_total = 0
    skipped_existing = 0
    batches = 0
    unreadable = 0
    started_at = time.perf_counter()
    started_dt = datetime.now(timezone.utc)
    last_print = started_at
    dimensions: int | None = None
    norm_samples: list[float] = []

    def flush() -> None:
        nonlocal pending, batches, inserted_total, dimensions, norm_samples
        if not pending:
            return
        texts = [item[4] for item in pending]
        vectors = generate_embeddings(texts)
        if len(vectors) != len(pending):
            raise RuntimeError("Embedding batch returned the wrong number of vectors.")
        rows = []
        for (path, object_id, start_line, end_line, _), vector in zip(pending, vectors):
            if dimensions is None:
                dimensions = len(vector)
            elif len(vector) != dimensions:
                raise RuntimeError("Embedding dimensions changed mid-index.")
            if stored_dimensions is not None and dimensions != stored_dimensions:
                raise RuntimeError("Embedding dimensions differ from the stored index.")
            normalized, norm = normalize(vector)
            norm_samples.append(norm)
            rows.append(
                (
                    repo_id,
                    path,
                    object_id,
                    start_line,
                    end_line,
                    settings.embedding_provider,
                    settings.embedding_model,
                    len(normalized),
                    json.dumps(normalized),
                )
            )
        with get_connection() as connection:
            before = connection.execute(
                "SELECT COUNT(*) FROM repository_embeddings "
                "WHERE repository_id=? AND provider=? AND model=?",
                (repo_id, settings.embedding_provider, settings.embedding_model),
            ).fetchone()[0]
            connection.executemany(
                "INSERT OR IGNORE INTO repository_embeddings "
                "(repository_id, path, object_id, start_line, end_line, "
                " provider, model, dimensions, embedding) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                rows,
            )
            after = connection.execute(
                "SELECT COUNT(*) FROM repository_embeddings "
                "WHERE repository_id=? AND provider=? AND model=?",
                (repo_id, settings.embedding_provider, settings.embedding_model),
            ).fetchone()[0]
        inserted_total += after - before
        for key in [(item[0], item[1], item[2], item[3]) for item in pending]:
            existing.add(key)
        batches += 1
        pending = []
        elapsed = time.perf_counter() - started_at
        print(
            f"batch={batches} inserted={after - before} total_embeddings={after} "
            f"skipped_existing={skipped_existing} elapsed={elapsed:.0f}s",
            flush=True,
        )

    files_to_process = files
    if args.scope == "source-only":
        files_to_process = [
            file for file in files
            if Path(file.path).suffix.lower() in SOURCE_EXTENSIONS
        ]

    for file in files_to_process:
        if not file.is_readable:
            unreadable += 1
            continue
        try:
            content = read_file_content(WORKSPACE / repo_id, file).content
        except Exception:
            unreadable += 1
            continue
        for start_line, end_line, snippet in chunk_content(content):
            key = (file.path, file.object_id, start_line, end_line)
            all_keys.add(key)
            if key in existing:
                skipped_existing += 1
                continue
            pending.append((file.path, file.object_id, start_line, end_line, snippet))
            if len(pending) >= args.batch_size:
                flush()
        if time.perf_counter() - last_print > 30:
            last_print = time.perf_counter()
            print(
                f"progress files={len(files)} pending={len(pending)} "
                f"existing_keys={len(existing)} all_keys={len(all_keys)} "
                f"elapsed={time.perf_counter() - started_at:.0f}s",
                flush=True,
            )

    flush()
    after_counts = counts(repo_id)
    elapsed = time.perf_counter() - started_at
    manifest = {
        "repo": args.repo,
        "repository_id": repo_id,
        "scope": args.scope,
        "batch_size": args.batch_size,
        "provider": settings.embedding_provider,
        "model": settings.embedding_model,
        "dimensions": dimensions,
        "started_at": started_dt.isoformat(),
        "elapsed_s": round(elapsed, 1),
        "batches": batches,
        "inserted_this_run": inserted_total,
        "skipped_existing": skipped_existing,
        "unreadable": unreadable,
        "backup_db": str(backup_path) if backup_path else None,
        "backup_sha256": backup_hash,
        "counts_before": before_counts,
        "counts_after": after_counts,
        "embedded_keys": len(existing),
        "seen_keys": len(all_keys),
        "coverage": (
            round(len(existing) / len(all_keys), 4) if all_keys else 0.0
        ),
        "norm_samples": len(norm_samples),
        "norm_min": round(min(norm_samples), 6) if norm_samples else None,
        "norm_max": round(max(norm_samples), 6) if norm_samples else None,
        "frozen": False,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps(manifest, indent=2), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())