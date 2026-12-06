"""Measure repository-scoped hybrid retrieval against expected source paths."""

import argparse
import json
import sys
from pathlib import Path
from time import perf_counter

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.embedding_indexer import retrieve_hybrid
from app.services.file_storage import list_files
from app.services.repository_service import WORKSPACE
from app.services.repository_storage import get_repository


def score_paths(
    retrieved_paths: list[str],
    expected_paths: set[str],
) -> tuple[float, float]:
    if not expected_paths:
        return 0.0, 0.0
    hits = len(set(retrieved_paths) & expected_paths)
    reciprocal_rank = next(
        (
            1.0 / rank
            for rank, path in enumerate(retrieved_paths, start=1)
            if path in expected_paths
        ),
        0.0,
    )
    return hits / len(expected_paths), reciprocal_rank


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository-id", required=True)
    parser.add_argument("--query", required=True)
    parser.add_argument("--expected-path", action="append", default=[])
    parser.add_argument("--limit", type=int, default=8)
    args = parser.parse_args()
    if not 1 <= args.limit <= 100:
        parser.error("--limit must be between 1 and 100")

    repository = get_repository(args.repository_id)
    if repository is None:
        parser.error("Repository ID is not present in the local database.")
    repository_path = WORKSPACE / args.repository_id
    if not repository_path.is_dir():
        parser.error("The repository snapshot is not available locally.")

    started_at = perf_counter()
    mode, citations = retrieve_hybrid(
        args.repository_id,
        repository_path,
        list_files(args.repository_id),
        args.query,
        args.limit,
    )
    elapsed_ms = round((perf_counter() - started_at) * 1000, 3)
    paths = [citation.path for citation in citations]
    recall, reciprocal_rank = score_paths(paths, set(args.expected_path))
    print(json.dumps({
        "query": args.query,
        "retrieval_mode": mode,
        "retrieval_ms": elapsed_ms,
        "limit": args.limit,
        "expected_paths": args.expected_path,
        "retrieved_paths": paths,
        "recall_at_k": round(recall, 4),
        "reciprocal_rank": round(reciprocal_rank, 4),
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
