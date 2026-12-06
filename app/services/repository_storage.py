"""Persistent repository metadata storage."""

import json

from app.core.database import get_connection
from app.models.repository import RepositoryMetadata
from app.models.repository_file import RepositoryFile
from app.services.file_storage import row_to_file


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
        head_commit=row["head_commit"],
    )


def save_repository(repository: RepositoryMetadata):
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO repositories (
                id, name, owner, url, branch,
                total_files, languages, status, head_commit
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                name = excluded.name,
                owner = excluded.owner,
                url = excluded.url,
                branch = excluded.branch,
                total_files = excluded.total_files,
                languages = excluded.languages,
                status = excluded.status,
                head_commit = excluded.head_commit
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
                repository.head_commit,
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


def apply_repository_refresh(
    repository: RepositoryMetadata,
    files: list[RepositoryFile],
) -> tuple[list[RepositoryFile], int, int]:
    """Atomically update repository metadata and only changed file rows."""

    if any(file.repository_id != repository.id for file in files):
        raise ValueError("Repository ID mismatch.")

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT * FROM repository_files
            WHERE repository_id = ?
            """,
            (repository.id,),
        ).fetchall()
        existing = {
            row["path"]: row_to_file(row)
            for row in rows
        }
        incoming = {file.path: file for file in files}
        changed = [
            file
            for path, file in incoming.items()
            if (
                path not in existing
                or existing[path].object_id != file.object_id
                or existing[path].language != file.language
                or existing[path].size_bytes != file.size_bytes
                or existing[path].is_readable != file.is_readable
                or existing[path].is_binary != file.is_binary
            )
        ]
        deleted_paths = set(existing) - set(incoming)

        for path in set(file.path for file in changed) | deleted_paths:
            connection.execute(
                """
                DELETE FROM repository_files
                WHERE repository_id = ? AND path = ?
                """,
                (repository.id, path),
            )

        connection.executemany(
            """
            INSERT INTO repository_files (
                repository_id, path, name, extension, language,
                size_bytes, object_id, is_binary, is_readable
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    file.repository_id,
                    file.path,
                    file.name,
                    file.extension,
                    file.language,
                    file.size_bytes,
                    file.object_id,
                    file.is_binary,
                    file.is_readable,
                )
                for file in changed
            ],
        )
        connection.execute(
            """
            UPDATE repositories
            SET head_commit = ?, total_files = ?, languages = ?,
                branch = ?, status = ?
            WHERE id = ?
            """,
            (
                repository.head_commit,
                repository.total_files,
                json.dumps(repository.languages),
                repository.branch,
                repository.status,
                repository.id,
            ),
        )

    changed_paths = {file.path for file in changed}
    return (
        [file for file in files if file.path in changed_paths],
        len(deleted_paths),
        len(files) - len(changed),
    )
