"""Complete fastapi embeddings by looping the incremental indexer until done.

Resumable: skips already-embedded chunks. Run in background.
"""
import sys
import time

sys.path.insert(0, ".")

from app.services.embedding_indexer import index_embeddings
from app.services.repository_service import WORKSPACE
from app.services.file_storage import list_files

REPO_ID = "e3cb8f5e78934ac38940244bf0d4020f"


def main() -> int:
    files = list_files(REPO_ID)
    total = 0
    started = time.perf_counter()
    while True:
        summary = index_embeddings(REPO_ID, WORKSPACE / REPO_ID, files)
        total += summary.indexed_chunks
        print(
            f"indexed this run={summary.indexed_chunks} total={total} "
            f"more={summary.more_chunks_available} elapsed={time.perf_counter() - started:.0f}s",
            flush=True,
        )
        if not summary.more_chunks_available:
            break
        if time.perf_counter() - started > 3600:  # safety cap 1h
            print("safety cap reached")
            break
    print(f"DONE total_indexed={total}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
