"""Eligibility checks for paths returned by Git tree listings."""

import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Iterator


REGULAR_FILE_MODES = {b"100644", b"100755"}
OBJECT_ID_PATTERN = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})")


@dataclass(frozen=True)
class GitTreeFile:
    path: str
    object_id: str
    size_bytes: int


def iter_eligible_git_files(output: bytes) -> Iterator[GitTreeFile]:
    """Yield regular blob files with safe, valid UTF-8 repository paths."""

    for entry in output.split(b"\x00"):
        if not entry:
            continue

        metadata, raw_path = entry.split(b"\t", 1)
        fields = metadata.split()
        if len(fields) != 4:
            continue

        mode, object_type, raw_object_id, raw_size = fields
        if mode not in REGULAR_FILE_MODES or object_type != b"blob":
            continue

        try:
            path = raw_path.decode("utf-8")
            object_id = raw_object_id.decode("ascii")
            size_bytes = int(raw_size)
        except (UnicodeDecodeError, ValueError):
            continue

        if (
            not OBJECT_ID_PATTERN.fullmatch(object_id)
            or size_bytes < 0
            or not is_safe_repository_path(path)
        ):
            continue

        yield GitTreeFile(
            path=path,
            object_id=object_id,
            size_bytes=size_bytes,
        )


def is_safe_repository_path(path: str) -> bool:
    """Reject paths that cannot safely be represented as repository-relative POSIX paths."""

    file_path = PurePosixPath(path)
    return bool(path) and not (
        file_path.is_absolute()
        or ".." in file_path.parts
        or "\\" in path
    )
