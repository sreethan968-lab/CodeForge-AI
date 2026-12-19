"""Index the fastapi repository for Phase 6 evaluation.

Run once (or after refresh) to populate symbols, search documents, and
embeddings so the four architectures can be evaluated against real code.

Usage:
    python scripts/index_eval_repo.py <repo_id>
"""
import sys
import time
from pathlib import Path

from app.core.database import get_connection
from app.services.repository_service import WORKSPACE
from app.services.file_indexer import index_repository
from app.services.file_storage import save_files
from app.services.symbol_indexer import index_repository_structure
from app.services.search_indexer import index_repository_search
from app.services.embedding_indexer import index_embeddings


def main(repo_id: str) -> int:
    repository_path = WORKSPACE / repo_id
    if not repository_path.is_dir():
        print(f"Repository worktree not found: {repository_path}")
        return 1

    print(f"Indexing files for {repo_id} ...")
    files = index_repository(repo_id, repository_path)
    save_files(repo_id, files)
    print(f"  files indexed: {len(files)}")

    print("Indexing symbols (Tree-sitter) ...")
    t0 = time.perf_counter()
    structure_summary = index_repository_structure(repo_id, repository_path, files)
    print(
        f"  structures: indexed={structure_summary.indexed_files} "
        f"parsed={structure_summary.parsed_files} "
        f"errors={structure_summary.error_files} "
        f"unsupported={structure_summary.unsupported_files} "
        f"skipped={structure_summary.skipped_files} "
        f"({time.perf_counter() - t0:.1f}s)"
    )

    print("Indexing search documents (lexical) ...")
    t0 = time.perf_counter()
    search_summary = index_repository_search(repo_id, repository_path, files)
    print(
        f"  search docs: {search_summary.indexed_files} "
        f"skipped={search_summary.skipped_files} "
        f"({time.perf_counter() - t0:.1f}s)"
    )

    print("Indexing embeddings (Ollama nomic-embed-text) ...")
    t0 = time.perf_counter()
    total_indexed = 0
    try:
        # Loop until no more chunks are available (indexing is incremental).
        while True:
            emb_summary = index_embeddings(repo_id, repository_path, files)
            total_indexed += emb_summary.indexed_chunks
            if not emb_summary.more_chunks_available:
                break
        print(
            f"  embeddings: chunks_indexed={total_indexed} "
            f"({time.perf_counter() - t0:.1f}s)"
        )
    except Exception as exc:
        # Embeddings are optional for lexical-only evaluation; semantic
        # retrieval falls back gracefully if they remain unavailable.
        print(f"  embeddings skipped/unavailable: {exc}")

    # Report counts
    with get_connection() as conn:
        syms = conn.execute(
            "SELECT COUNT(*) FROM repository_symbols WHERE repository_id=?", (repo_id,)
        ).fetchone()[0]
        docs = conn.execute(
            "SELECT COUNT(*) FROM repository_search_documents WHERE repository_id=?",
            (repo_id,),
        ).fetchone()[0]
        embs = conn.execute(
            "SELECT COUNT(*) FROM repository_embeddings WHERE repository_id=?", (repo_id,)
        ).fetchone()[0]
    print(f"Totals -> symbols={syms} search_docs={docs} embeddings={embs}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python scripts/index_eval_repo.py <repo_id>")
        sys.exit(2)
    sys.exit(main(sys.argv[1]))
