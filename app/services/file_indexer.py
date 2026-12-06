"""Read-only repository file indexing."""

import subprocess
from collections import Counter
from pathlib import Path, PurePosixPath
from typing import Iterable

from app.models.repository_file import RepositoryFile
from app.services.git_tree import iter_eligible_git_files
from app.services.language_detector import detect_language


MAX_FILE_SIZE = 1024 * 1024

BINARY_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp",
    ".ico", ".pdf", ".zip", ".rar", ".7z",
    ".exe", ".dll", ".so", ".bin", ".mp3",
    ".mp4", ".wav", ".woff", ".woff2",
    ".ttf", ".otf", ".pyc", ".class",
}


def index_repository(
    repository_id: str,
    repository_path: Path,
) -> list[RepositoryFile]:

    result = subprocess.run(
        [
            "git",
            "--git-dir",
            str(repository_path.resolve()),
            "ls-tree",
            "-r",
            "-l",
            "-z",
            "HEAD",
        ],
        capture_output=True,
        check=True,
        timeout=30,
    )

    indexed_files = []

    for git_file in iter_eligible_git_files(result.stdout):
        path = git_file.path
        file_path = PurePosixPath(path)

        extension = file_path.suffix.lower()
        size_bytes = git_file.size_bytes

        is_binary = (
            True
            if extension in BINARY_EXTENSIONS
            else None
        )

        is_readable = (
            is_binary is not True
            and size_bytes <= MAX_FILE_SIZE
        )

        indexed_files.append(
            RepositoryFile(
                repository_id=repository_id,
                path=path,
                name=file_path.name,
                extension=extension,
                language=detect_language(path),
                size_bytes=size_bytes,
                object_id=git_file.object_id,
                is_binary=is_binary,
                is_readable=is_readable,
            )
        )

    return sorted(
        indexed_files,
        key=lambda file: file.path,
    )


def summarize_indexed_files(
    files: Iterable[RepositoryFile],
) -> tuple[int, dict[str, int]]:
    file_list = list(files)
    languages = Counter(
        file.language
        for file in file_list
        if file.language != "Unknown"
    )
    return len(file_list), dict(languages)
