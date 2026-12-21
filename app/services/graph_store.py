"""Revision-aware persistence for repository intelligence graphs.

The graph is a derived artifact. It is cached separately from the research
index so the frozen metadata database is not modified by graph requests. A
cache entry is keyed by the repository HEAD commit plus the full file object-id
set; a refresh changes that key and invalidates the old entry.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from hashlib import sha256
from pathlib import Path
from typing import Any

from app.core.config import settings
from app.models.graph import GraphData

logger = logging.getLogger(__name__)

DB_PATH = settings.data_dir / "codeforge_graph.db"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS repository_graphs (
    repository_id TEXT NOT NULL,
    revision TEXT NOT NULL,
    head_commit TEXT,
    node_count INTEGER NOT NULL,
    edge_count INTEGER NOT NULL,
    payload TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (repository_id, revision)
);
CREATE INDEX IF NOT EXISTS idx_repository_graphs_repository
ON repository_graphs(repository_id, created_at);
"""


def _connect() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_graph_database() -> None:
    with _connect() as connection:
        connection.executescript(_SCHEMA)


def graph_revision(repository_id: str, head_commit: str | None, files: list[Any]) -> str:
    """Return a deterministic key for the exact indexed tree."""

    parts = [repository_id, head_commit or "", str(len(files))]
    for file in sorted(files, key=lambda item: item.path):
        parts.append(f"{file.path}\x1f{file.object_id}")
    return sha256("\n".join(parts).encode("utf-8")).hexdigest()


def get_cached_graph(repository_id: str, revision: str) -> GraphData | None:
    try:
        initialize_graph_database()
        with _connect() as connection:
            row = connection.execute(
                """
                SELECT payload FROM repository_graphs
                WHERE repository_id = ? AND revision = ?
                """,
                (repository_id, revision),
            ).fetchone()
        if row is None:
            return None
        return GraphData.model_validate_json(str(row["payload"]))
    except Exception:
        logger.warning("Graph cache read failed; rebuilding graph", exc_info=True)
        return None


def save_graph(graph: GraphData, revision: str) -> bool:
    try:
        initialize_graph_database()
        payload = json.dumps(
            graph.model_dump(mode="json"),
            separators=(",", ":"),
            ensure_ascii=False,
        )
        with _connect() as connection:
            connection.execute(
                """
                INSERT INTO repository_graphs (
                    repository_id, revision, head_commit,
                    node_count, edge_count, payload
                )
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(repository_id, revision) DO UPDATE SET
                    head_commit = excluded.head_commit,
                    node_count = excluded.node_count,
                    edge_count = excluded.edge_count,
                    payload = excluded.payload,
                    created_at = CURRENT_TIMESTAMP
                """,
                (
                    graph.repository_id,
                    revision,
                    graph.head_commit,
                    graph.stats.node_count,
                    graph.stats.edge_count,
                    payload,
                ),
            )
        return True
    except Exception:
        logger.warning("Graph persistence failed; serving an uncached graph", exc_info=True)
        return False


def invalidate_graph(repository_id: str) -> bool:
    try:
        initialize_graph_database()
        with _connect() as connection:
            connection.execute(
                "DELETE FROM repository_graphs WHERE repository_id = ?",
                (repository_id,),
            )
        return True
    except Exception:
        logger.warning("Graph cache invalidation failed", exc_info=True)
        return False