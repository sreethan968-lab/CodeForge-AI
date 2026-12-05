"""Persistent repository metadata storage."""

import json

from app.core.database import get_connection
from app.models.repository import RepositoryMetadata


def row_to_repository(row) -> RepositoryMetadata:
    return RepositoryMetadata(
        id=row["id"],
        name=row["name"],
        owner=row["owner"],
        url=row["url"],
        branch=row["branch"],
        total_files=row["total_files"],
        languages=json.loads(row["languages"]),
        status=row["status"],
    )


def save_repository(repository: RepositoryMetadata):
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO repositories (
                id, name, owner, url, branch,
                total_files, languages, status
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                owner = excluded.owner,
                url = excluded.url,
                branch = excluded.branch,
                total_files = excluded.total_files,
                languages = excluded.languages,
                status = excluded.status
            """,
            (
                repository.id,
                repository.name,
                repository.owner,
                repository.url,
                repository.branch,
                repository.total_files,
                json.dumps(repository.languages),
                repository.status,
            ),
        )


def list_repositories() -> list[RepositoryMetadata]:
    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT * FROM repositories
            ORDER BY created_at DESC, id DESC
            """
        ).fetchall()

    return [row_to_repository(row) for row in rows]


def get_repository(
    repository_id: str,
) -> RepositoryMetadata | None:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM repositories WHERE id = ?",
            (repository_id,),
        ).fetchone()

    if row is None:
        return None

    return row_to_repository(row)

def get_repository_by_url(
    url: str,
) -> RepositoryMetadata | None:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT * FROM repositories
            WHERE url = ? COLLATE NOCASE
            ORDER BY created_at DESC, id DESC
            LIMIT 1
            """,
            (url,),
        ).fetchone()

    if row is None:
        return None

    return row_to_repository(row)
