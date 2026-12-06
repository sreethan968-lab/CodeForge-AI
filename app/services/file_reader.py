"""Safe, read-only source code retrieval."""

import subprocess
from pathlib import Path

from app.models.repository_file import (
    RepositoryFile,
    FileContent,
)
from app.services.file_indexer import MAX_FILE_SIZE
from app.services.git_tree import OBJECT_ID_PATTERN


def read_file_content(
    repository_path: Path,
    file: RepositoryFile,
) -> FileContent:

    if file.is_binary is True:
        raise ValueError(
            "Binary files cannot be previewed."
        )

    if file.size_bytes > MAX_FILE_SIZE:
        raise ValueError(
            "File exceeds the 1 MiB preview limit."
        )

    if not file.is_readable:
        raise ValueError(
            "This file cannot be previewed."
        )

    if not OBJECT_ID_PATTERN.fullmatch(
        file.object_id
    ):
        raise ValueError("Invalid Git object ID.")

    command = [
        "git",
        "--git-dir",
        str(repository_path.resolve()),
        "--no-replace-objects",
        "cat-file",
    ]

    size_result = subprocess.run(
        command + ["-s", file.object_id],
        capture_output=True,
        check=True,
        timeout=15,
    )

    actual_size = int(size_result.stdout.strip())

    if actual_size > MAX_FILE_SIZE:
        raise ValueError(
            "File exceeds the preview limit."
        )

    result = subprocess.run(
        command + ["blob", file.object_id],
        capture_output=True,
        check=True,
        timeout=15,
    )

    raw_content = result.stdout

    if len(raw_content) > MAX_FILE_SIZE:
        raise ValueError(
            "File exceeds the preview limit."
        )

    if b"\x00" in raw_content:
        raise ValueError(
            "Binary files cannot be previewed."
        )

    try:
        content = raw_content.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError(
            "File is not valid UTF-8 text."
        ) from exc

    return FileContent(
        path=file.path,
        language=file.language,
        size_bytes=len(raw_content),
        content=content,
        line_count=len(content.splitlines()),
    )

