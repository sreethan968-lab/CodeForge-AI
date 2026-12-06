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
import shutil
import subprocess
import tempfile
from pathlib import Path
from uuid import uuid4
from urllib.parse import quote

import httpx

from app.core.config import settings


WORKSPACE = settings.data_dir / "repositories"


def check_repository_size(owner: str, repository: str) -> None:
    """Reject repositories above the configured limit before cloning."""
    url = (
        "https://api.github.com/repos/"
        f"{quote(owner, safe='')}/{quote(repository, safe='')}"
    )
    try:
        response = httpx.get(
            url,
            headers={
                "Accept": "application/vnd.github+json",
                "User-Agent": "CodeForge-AI",
            },
            timeout=httpx.Timeout(8.0, connect=3.0),
            follow_redirects=False,
        )
        response.raise_for_status()
        data = response.json()
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            raise ValueError("The public GitHub repository was not found.") from exc
        if exc.response.status_code == 403 or exc.response.status_code == 429:
            raise ValueError(
                "GitHub temporarily refused the repository size check."
            ) from exc
        raise ValueError("Unable to validate the GitHub repository size.") from exc
    except (httpx.RequestError, ValueError) as exc:
        raise ValueError("Unable to validate the GitHub repository size.") from exc

    size_kb = data.get("size") if isinstance(data, dict) else None
    if not isinstance(size_kb, int) or size_kb < 0:
        raise ValueError("GitHub returned invalid repository size metadata.")
    if size_kb > settings.max_repository_size_mb * 1024:
        raise ValueError(
            f"Repository exceeds the {settings.max_repository_size_mb} MB import limit."
        )


def _directory_size(path: Path) -> int:
    return sum(
        item.stat().st_size
        for item in path.rglob("*")
        if item.is_file() and not item.is_symlink()
    )


def validate_repository_file_count(total_files: int) -> None:
    if total_files > settings.max_repository_files:
        raise ValueError(
            "Repository exceeds the "
            f"{settings.max_repository_files} file import limit."
        )


def clone_repository(url: str) -> tuple[str, Path]:
    """Import a GitHub repository without checking out code."""

    owner, repository = validate_repository_url(url)
    canonical_url = f"https://github.com/{owner}/{repository}.git"
    check_repository_size(owner, repository)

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

        try:
            subprocess.run(
                command,
                check=True,
                capture_output=True,
                text=True,
                timeout=settings.import_timeout_seconds,
                env=env,
                cwd=WORKSPACE,
            )
            size_limit = settings.max_repository_size_mb * 1024 * 1024
            if _directory_size(destination) > size_limit:
                shutil.rmtree(destination)
                raise ValueError(
                    f"Repository exceeds the {settings.max_repository_size_mb} MB import limit."
                )
        except Exception:
            if destination.exists():
                shutil.rmtree(destination)
            raise

    return repository_id, destination


from app.models.repository import RepositoryMetadata
from app.services.file_scanner import scan_repository


def import_repository(url: str) -> RepositoryMetadata:
    owner, name = validate_repository_url(url)
    repository_id, path = clone_repository(url)
    scan = scan_repository(path)
    try:
        validate_repository_file_count(scan["total_files"])
    except ValueError:
        shutil.rmtree(path)
        raise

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
