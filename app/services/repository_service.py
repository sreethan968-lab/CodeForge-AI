"""Repository validation and import services."""

import re


GITHUB_URL_PATTERN = re.compile(
    r"https://github\.com/"
    r"([A-Za-z0-9][A-Za-z0-9-]{0,38})/"
    r"([A-Za-z0-9_.-]{1,100})/?"
)


def validate_repository_url(url: str) -> tuple[str, str]:
    """Validate a GitHub URL and return owner and repository."""

    match = GITHUB_URL_PATTERN.fullmatch(url.strip())

    if not match:
        raise ValueError("Enter a valid HTTPS GitHub repository URL.")

    owner, repository = match.groups()

    if repository.endswith(".git"):
        repository = repository[:-4]

    if not repository or repository in {".", ".."}:
        raise ValueError("Invalid repository name.")

    return owner, repository


import os
import subprocess
import tempfile
from pathlib import Path
from uuid import uuid4


WORKSPACE = (
    Path(__file__).resolve().parents[2]
    / "workspace"
    / "repositories"
)


def clone_repository(url: str) -> tuple[str, Path]:
    """Import a GitHub repository without checking out code."""

    owner, repository = validate_repository_url(url)
    canonical_url = f"https://github.com/{owner}/{repository}.git"

    repository_id = uuid4().hex
    WORKSPACE.mkdir(parents=True, exist_ok=True)
    destination = WORKSPACE / repository_id

    with tempfile.TemporaryDirectory() as config_dir:
        env = {
            key: value
            for key, value in os.environ.items()
            if not key.upper().startswith("GIT_")
        }

        env.update({
            "GIT_TERMINAL_PROMPT": "0",
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": str(Path(config_dir) / "gitconfig"),
            "GIT_ALLOW_PROTOCOL": "https",
        })

        command = [
            "git",
            "-c", "credential.helper=",
            "-c", "http.followRedirects=false",
            "clone",
            "--bare",
            "--depth", "1",
            "--single-branch",
            "--no-tags",
            "--",
            canonical_url,
            str(destination),
        ]

        subprocess.run(
            command,
            check=True,
            capture_output=True,
            text=True,
            timeout=120,
            env=env,
            cwd=WORKSPACE,
        )

    return repository_id, destination


from app.models.repository import RepositoryMetadata
from app.services.file_scanner import scan_repository


def import_repository(url: str) -> RepositoryMetadata:
    owner, name = validate_repository_url(url)
    repository_id, path = clone_repository(url)
    scan = scan_repository(path)

    branch = subprocess.run(
        [
            "git",
            "--git-dir", str(path),
            "symbolic-ref",
            "--short",
            "HEAD",
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=15,
    ).stdout.strip()

    head_commit = subprocess.run(
        [
            "git",
            "--git-dir", str(path),
            "rev-parse",
            "--verify",
            "HEAD^{commit}",
        ],
        capture_output=True,
        check=True,
        timeout=15,
    ).stdout.decode("ascii").strip()

    return RepositoryMetadata(
        id=repository_id,
        name=name,
        owner=owner,
        url=f"https://github.com/{owner}/{name}",
        branch=branch,
        total_files=scan["total_files"],
        languages=scan["languages"],
        head_commit=head_commit,
    )
