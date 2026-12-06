"""Persistent storage for indexed repository files."""

from app.core.database import get_connection
from app.models.repository_file import RepositoryFile


def row_to_file(row) -> RepositoryFile:
    return RepositoryFile(
        repository_id=row["repository_id"],
        path=row["path"],
        name=row["name"],
        extension=row["extension"],
        language=row["language"],
        size_bytes=row["size_bytes"],
        object_id=row["object_id"],
        is_binary=(
            None
            if row["is_binary"] is None
            else bool(row["is_binary"])
        ),
        is_readable=bool(row["is_readable"]),
    )


def save_files(
    repository_id: str,
    files: list[RepositoryFile],
):
    if any(
        file.repository_id != repository_id
        for file in files
    ):
        raise ValueError("Repository ID mismatch.")

    with get_connection() as connection:
        connection.execute(
            """
            DELETE FROM repository_files
            WHERE repository_id = ?
            """,
            (repository_id,),
        )

        connection.executemany(
            """
            INSERT INTO repository_files (
                repository_id,
                path,
                name,
                extension,
                language,
                size_bytes,
                object_id,
                is_binary,
                is_readable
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
                for file in files
            ],
        )


def list_files(
    repository_id: str,
) -> list[RepositoryFile]:

    with get_connection() as connection:
        rows = connection.execute(
            """
            SELECT * FROM repository_files
            WHERE repository_id = ?
            ORDER BY path
            """,
            (repository_id,),
        ).fetchall()

    return [row_to_file(row) for row in rows]


def get_file(
    repository_id: str,
    path: str,
) -> RepositoryFile | None:

    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT * FROM repository_files
            WHERE repository_id = ?
            AND path = ?
            """,
            (repository_id, path),
        ).fetchone()

    if row is None:
        return None

    return row_to_file(row)
