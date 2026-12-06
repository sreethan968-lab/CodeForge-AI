"""Read-only parsing and persistent indexing of repository symbols."""

import subprocess
from pathlib import Path
from typing import Iterable

from app.models.code_structure import (
    CodeSymbol,
    FileStructure,
    StructureIndexSummary,
)
from app.models.repository_file import RepositoryFile
from app.services.code_parsing.registry import parser_registry
from app.services.file_reader import read_file_content
from app.services.symbol_storage import (
    get_file_structure,
    save_file_structures,
)


def _analyze_file(
    repository_id: str,
    repository_path: Path,
    file: RepositoryFile,
) -> FileStructure:
    can_index = file.is_readable and parser_registry.supports(file.language)

    if not file.is_readable:
        return FileStructure(
            repository_id=repository_id,
            path=file.path,
            object_id=file.object_id,
            language=file.language,
            status="skipped",
            error="This file is binary or exceeds the preview limit.",
            can_index=False,
        )

    if not parser_registry.supports(file.language):
        return FileStructure(
            repository_id=repository_id,
            path=file.path,
            object_id=file.object_id,
            language=file.language,
            status="unsupported",
            error=f"No parser is registered for {file.language}.",
            can_index=False,
        )

    try:
        content = read_file_content(repository_path, file)
    except ValueError as exc:
        return FileStructure(
            repository_id=repository_id,
            path=file.path,
            object_id=file.object_id,
            language=file.language,
            status="error",
            error=str(exc),
            can_index=can_index,
        )
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError):
        return FileStructure(
            repository_id=repository_id,
            path=file.path,
            object_id=file.object_id,
            language=file.language,
            status="error",
            error="Unable to retrieve source content for parsing.",
            can_index=can_index,
        )

    result = parser_registry.parse(
        file.language,
        content.content.encode("utf-8"),
        file.path,
    )
    symbols = [
        CodeSymbol(
            repository_id=repository_id,
            path=file.path,
            object_id=file.object_id,
            language=file.language,
            name=symbol.name,
            kind=symbol.kind,
            signature=symbol.signature,
            start_line=symbol.start_line,
            end_line=symbol.end_line,
            parent_name=symbol.parent_name,
        )
        for symbol in result.symbols
    ]

    return FileStructure(
        repository_id=repository_id,
        path=file.path,
        object_id=file.object_id,
        language=file.language,
        status=result.status,
        error=result.error,
        can_index=can_index,
        symbols=symbols,
    )


def index_repository_structure(
    repository_id: str,
    repository_path: Path,
    files: Iterable[RepositoryFile],
) -> StructureIndexSummary:
    structures = [
        _analyze_file(repository_id, repository_path, file)
        for file in files
    ]
    save_file_structures(repository_id, structures)

    return StructureIndexSummary(
        repository_id=repository_id,
        indexed_files=len(structures),
        parsed_files=sum(item.status == "parsed" for item in structures),
        error_files=sum(item.status == "error" for item in structures),
        unsupported_files=sum(
            item.status == "unsupported" for item in structures
        ),
        skipped_files=sum(item.status == "skipped" for item in structures),
    )


def index_file_structure(
    repository_id: str,
    repository_path: Path,
    file: RepositoryFile,
) -> FileStructure:
    structure = _analyze_file(repository_id, repository_path, file)
    save_file_structures(repository_id, [structure])

    persisted = get_file_structure(repository_id, file.path)
    if persisted is None:
        raise RuntimeError("Saved file structure could not be retrieved.")

    persisted.can_index = structure.can_index
    return persisted
