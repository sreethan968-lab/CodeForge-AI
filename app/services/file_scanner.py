"""Read-only Git repository scanning."""

import subprocess
from collections import Counter
from pathlib import Path

from app.services.language_detector import detect_language


def scan_repository(repository_path: Path) -> dict:
    """Extract tracked file paths and language statistics."""

    result = subprocess.run(
        [
            "git",
            "--git-dir", str(repository_path.resolve()),
            "ls-tree",
            "-r",
            "-z",
            "HEAD",
        ],
        capture_output=True,
        check=True,
        timeout=30,
    )

    files = []
    languages = Counter()

    for entry in result.stdout.split(b"\x00"):
        if not entry:
            continue

        metadata, raw_path = entry.split(b"\t", 1)
        mode, object_type, object_id = metadata.split()

        if mode not in {b"100644", b"100755"}:
            continue

        file_path = raw_path.decode("utf-8", errors="replace")
        files.append(file_path)

        language = detect_language(file_path)

        if language != "Unknown":
            languages[language] += 1

    return {
        "total_files": len(files),
        "languages": dict(languages),
        "files": files,
    }
