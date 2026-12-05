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
            CREATE UNIQUE INDEX IF NOT EXISTS
            idx_repositories_unique_url
            ON repositories(url COLLATE NOCASE)
        """)
