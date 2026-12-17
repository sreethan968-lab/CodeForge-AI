"""Persistent storage for per-file parse results and symbols."""

from app.core.database import get_connection
from app.models.code_structure import CodeSymbol, FileStructure


def save_file_structures(
    repository_id: str,
    structures: list[FileStructure],
) -> None:
    for structure in structures:
        if structure.repository_id != repository_id:
            raise ValueError("Repository ID mismatch.")

        if structure.status in {"not_indexed", "stale"}:
            raise ValueError("Only completed analysis results can be saved.")

        if any(
            symbol.repository_id != repository_id
            or symbol.path != structure.path
            or symbol.object_id != structure.object_id
            for symbol in structure.symbols
        ):
            raise ValueError("Symbol metadata does not match its file.")

    with get_connection() as connection:
        for structure in structures:
            connection.execute(
                """
                DELETE FROM repository_file_analysis
                WHERE repository_id = ? AND path = ?
                """,
                (repository_id, structure.path),
            )
            connection.execute(
                """
                INSERT INTO repository_file_analysis (
                    repository_id, path, object_id, language, status, error
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    repository_id,
                    structure.path,
                    structure.object_id,
                    structure.language,
                    structure.status,
                    structure.error,
                ),
            )
            connection.executemany(
                """
                INSERT INTO repository_symbols (
                    repository_id, path, object_id, name, kind, signature,
                    start_line, end_line, parent_name
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        symbol.repository_id,
                        symbol.path,
                        symbol.object_id,
                        symbol.name,
                        symbol.kind,
                        symbol.signature,
                        symbol.start_line,
                        symbol.end_line,
                        symbol.parent_name,
                    )
                    for symbol in structure.symbols
                ],
            )


def get_file_structure(
    repository_id: str,
    path: str,
) -> FileStructure | None:
    with get_connection() as connection:
        row = connection.execute(
            """
            SELECT repository_id, path, object_id, language, status, error
            FROM repository_file_analysis
            WHERE repository_id = ? AND path = ?
            """,
            (repository_id, path),
        ).fetchone()

        if row is None:
            return None

        rows = connection.execute(
            """
            SELECT repository_symbols.symbol_id,
                   repository_symbols.repository_id,
                   repository_symbols.path,
                   repository_symbols.object_id,
                   repository_file_analysis.language,
                   repository_symbols.name,
                   repository_symbols.kind,
                   repository_symbols.signature,
                   repository_symbols.start_line,
                   repository_symbols.end_line,
                   repository_symbols.parent_name
            FROM repository_symbols
            JOIN repository_file_analysis
                USING (repository_id, path)
            WHERE repository_symbols.repository_id = ?
              AND repository_symbols.path = ?
            ORDER BY repository_symbols.start_line,
                     repository_symbols.symbol_id
            """,
            (repository_id, path),
        ).fetchall()

    return FileStructure(
        repository_id=row["repository_id"],
        path=row["path"],
        object_id=row["object_id"],
        language=row["language"],
        status=row["status"],
        error=row["error"],
        can_index=False,
        symbols=[CodeSymbol(**dict(symbol)) for symbol in rows],
    )


def find_symbols(
    repository_id: str,
    path: str | None = None,
    name: str | None = None,
    kind: str | None = None,
    parent_name: str | None = None,
) -> list[CodeSymbol]:
    """Read-only symbol lookup used by deterministic claim verification."""
    conditions: list[str] = ["repository_symbols.repository_id = ?"]
    parameters: list[object] = [repository_id]
    if path is not None:
        conditions.append("repository_symbols.path = ?")
        parameters.append(path)
    if name is not None:
        conditions.append("repository_symbols.name = ?")
        parameters.append(name)
    if kind is not None:
        conditions.append("repository_symbols.kind = ?")
        parameters.append(kind)
    if parent_name is not None:
        conditions.append("repository_symbols.parent_name = ?")
        parameters.append(parent_name)

    query = """
        SELECT repository_symbols.symbol_id,
               repository_symbols.repository_id,
               repository_symbols.path,
               repository_symbols.object_id,
               repository_file_analysis.language,
               repository_symbols.name,
               repository_symbols.kind,
               repository_symbols.signature,
               repository_symbols.start_line,
               repository_symbols.end_line,
               repository_symbols.parent_name
        FROM repository_symbols
        JOIN repository_file_analysis
            USING (repository_id, path)
        WHERE """ + " AND ".join(conditions) + """
        ORDER BY repository_symbols.path,
                 repository_symbols.start_line,
                 repository_symbols.symbol_id
    """

    with get_connection() as connection:
        rows = connection.execute(query, parameters).fetchall()

    return [CodeSymbol(**dict(row)) for row in rows]
