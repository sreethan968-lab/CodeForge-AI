"""Read-only Git repository scanning."""

import subprocess
from collections import Counter
from pathlib import Path

from app.services.git_tree import iter_eligible_git_files
from app.services.language_detector import detect_language


def scan_repository(repository_path: Path) -> dict:
    """Extract tracked file paths and language statistics."""

    result = subprocess.run(
        [
            "git",
            "--git-dir", str(repository_path.resolve()),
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

    files = []
    languages = Counter()

    for git_file in iter_eligible_git_files(result.stdout):
        files.append(git_file.path)

        language = detect_language(git_file.path)

        if language != "Unknown":
            languages[language] += 1

    return {
        "total_files": len(files),
        "languages": dict(languages),
        "files": files,
    }
