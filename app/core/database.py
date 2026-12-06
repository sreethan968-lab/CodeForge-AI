"""SQLite database configuration and initialization."""

import sqlite3
from pathlib import Path
from contextlib import contextmanager


DATABASE_PATH = (
    Path(__file__).resolve().parents[2]
    / "workspace"
    / "codeforge.db"
)


@contextmanager
def get_connection():
    DATABASE_PATH.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    connection = sqlite3.connect(
        DATABASE_PATH,
        timeout=10,
    )

    connection.row_factory = sqlite3.Row

    try:
        connection.execute("PRAGMA foreign_keys = ON")
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database():
    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS repositories (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                owner TEXT NOT NULL,
                url TEXT NOT NULL,
                branch TEXT NOT NULL,
                total_files INTEGER NOT NULL DEFAULT 0,
                languages TEXT NOT NULL DEFAULT '{}',
                status TEXT NOT NULL DEFAULT 'imported',
                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS repository_files (
                repository_id TEXT NOT NULL,
                path TEXT NOT NULL,
                name TEXT NOT NULL,
                extension TEXT NOT NULL,
                language TEXT NOT NULL,
                size_bytes INTEGER NOT NULL,
                object_id TEXT NOT NULL,
                is_binary INTEGER,
                is_readable INTEGER NOT NULL DEFAULT 1,

                PRIMARY KEY (repository_id, path),

                FOREIGN KEY (repository_id)
                    REFERENCES repositories(id)
                    ON DELETE CASCADE
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_files_language
            ON repository_files(repository_id, language)
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS repository_file_analysis (
                repository_id TEXT NOT NULL,
                path TEXT NOT NULL,
                object_id TEXT NOT NULL,
                language TEXT NOT NULL,
                status TEXT NOT NULL
                    CHECK(status IN ('parsed', 'error', 'unsupported', 'skipped')),
                error TEXT,

                PRIMARY KEY (repository_id, path),

                FOREIGN KEY (repository_id, path)
                    REFERENCES repository_files(repository_id, path)
                    ON DELETE CASCADE
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS repository_symbols (
                symbol_id INTEGER PRIMARY KEY AUTOINCREMENT,
                repository_id TEXT NOT NULL,
                path TEXT NOT NULL,
                object_id TEXT NOT NULL,
                name TEXT NOT NULL,
                kind TEXT NOT NULL
                    CHECK(kind IN ('function', 'class', 'method', 'import')),
                signature TEXT NOT NULL,
                start_line INTEGER NOT NULL,
                end_line INTEGER NOT NULL,
                parent_name TEXT,

                FOREIGN KEY (repository_id, path)
                    REFERENCES repository_file_analysis(repository_id, path)
                    ON DELETE CASCADE
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_symbols_file_location
            ON repository_symbols(repository_id, path, start_line, symbol_id)
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS repository_search_documents (
                repository_id TEXT NOT NULL,
                path TEXT NOT NULL,
                object_id TEXT NOT NULL,
                language TEXT NOT NULL,
                search_text TEXT NOT NULL,

                PRIMARY KEY (repository_id, path),

                FOREIGN KEY (repository_id, path)
                    REFERENCES repository_files(repository_id, path)
                    ON DELETE CASCADE
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS repository_workflow_runs (
                run_id TEXT PRIMARY KEY,
                repository_id TEXT NOT NULL,
                kind TEXT NOT NULL
                    CHECK(kind IN ('debug', 'refactor', 'test')),
                status TEXT NOT NULL
                    CHECK(status IN (
                        'pending_approval',
                        'approved',
                        'rejected',
                        'cancelled'
                    )),
                summary TEXT NOT NULL,
                    details TEXT,
                created_at TEXT NOT NULL
                    DEFAULT CURRENT_TIMESTAMP,

                FOREIGN KEY (repository_id)
                    REFERENCES repositories(id)
                    ON DELETE CASCADE
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_workflow_runs_repository
            ON repository_workflow_runs(repository_id, created_at)
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS repository_embeddings (
                repository_id TEXT NOT NULL,
                path TEXT NOT NULL,
                object_id TEXT NOT NULL,
                start_line INTEGER NOT NULL,
                end_line INTEGER NOT NULL,
                provider TEXT NOT NULL,
                model TEXT NOT NULL,
                dimensions INTEGER NOT NULL,
                embedding TEXT NOT NULL,

                PRIMARY KEY (
                    repository_id,
                    path,
                    object_id,
                    start_line,
                    end_line,
                    provider,
                    model
                ),

                FOREIGN KEY (repository_id, path)
                    REFERENCES repository_files(repository_id, path)
                    ON DELETE CASCADE
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_repository_embeddings_revision
            ON repository_embeddings(repository_id, path, object_id)
        """)

        connection.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS
            idx_repositories_unique_url
            ON repositories(url COLLATE NOCASE)
        """)

        repository_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(repositories)"
            ).fetchall()
        }
        if "head_commit" not in repository_columns:
            connection.execute(
                "ALTER TABLE repositories ADD COLUMN head_commit TEXT"
            )

        workflow_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(repository_workflow_runs)"
            ).fetchall()
        }
        if "details" not in workflow_columns:
            connection.execute(
                "ALTER TABLE repository_workflow_runs ADD COLUMN details TEXT"
            )
