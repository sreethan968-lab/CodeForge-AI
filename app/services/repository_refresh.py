"""Explicit, atomic refresh of an imported public GitHub snapshot."""

import os
import re
import subprocess
import tempfile
from pathlib import Path

from app.core.config import settings
from app.models.repository import RepositoryMetadata
from app.models.repository_refresh import (
    RepositoryRefreshSummary,
    RepositoryRevisionStatus,
)
from app.services.embedding_indexer import index_embeddings
from app.services.graph_store import invalidate_graph
from app.services.ai_provider import delete_qdrant_paths, qdrant_available
from app.services.file_indexer import index_repository, summarize_indexed_files
from app.services.file_storage import list_files
from app.services.repository_service import (
    _directory_size,
    validate_repository_file_count,
    validate_repository_url,
)
from app.services.repository_storage import apply_repository_refresh
from app.services.search_indexer import index_search_files
from app.services.symbol_indexer import index_repository_structure
from app.services.symbol_storage import get_file_structure


GIT_BRANCH_PATTERN = re.compile(r"^[A-Za-z0-9._/-]{1,250}$")
GIT_COMMIT_PATTERN = re.compile(r"^[0-9a-f]{40,64}$")


def _git_environment(config_dir: Path) -> dict[str, str]:
    environment = {
        key: value
        for key, value in os.environ.items()
        if not key.upper().startswith("GIT_")
    }
    environment.update({
        "GIT_TERMINAL_PROMPT": "0",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": str(config_dir / "gitconfig"),
        "GIT_ALLOW_PROTOCOL": "https",
    })
    return environment


def _canonical_remote(repository: RepositoryMetadata) -> str:
    owner, name = validate_repository_url(repository.url)
    if not GIT_BRANCH_PATTERN.fullmatch(repository.branch):
        raise ValueError("Stored repository branch is invalid.")
    return f"https://github.com/{owner}/{name}.git"


def _head_commit(repository_path: Path) -> str:
    result = subprocess.run(
        [
            "git",
            "--git-dir",
            str(repository_path.resolve()),
            "rev-parse",
            "--verify",
            "HEAD^{commit}",
        ],
        capture_output=True,
        check=True,
        timeout=15,
    )
    commit = result.stdout.decode("ascii").strip()
    if not GIT_COMMIT_PATTERN.fullmatch(commit):
        raise RuntimeError("Git returned an invalid commit identifier.")
    return commit


def get_remote_head(repository: RepositoryMetadata) -> str:
    remote = _canonical_remote(repository)
    with tempfile.TemporaryDirectory(prefix="codeforge-git-config-") as raw_dir:
        config_dir = Path(raw_dir)
        result = subprocess.run(
            [
                "git",
                "-c",
                "credential.helper=",
                "-c",
                "http.followRedirects=false",
                "ls-remote",
                "--heads",
                "--",
                remote,
                f"refs/heads/{repository.branch}",
            ],
            capture_output=True,
            check=True,
            timeout=30,
            env=_git_environment(config_dir),
        )
    lines = result.stdout.decode("ascii", errors="strict").splitlines()
    if not lines:
        raise RuntimeError(
            "The configured repository branch is not available remotely."
        )
    commit = lines[0].split("\t", 1)[0]
    if not GIT_COMMIT_PATTERN.fullmatch(commit):
        raise RuntimeError("Git returned an invalid remote commit identifier.")
    return commit


def check_repository_revision(
    repository: RepositoryMetadata,
    repository_path: Path,
) -> RepositoryRevisionStatus:
    indexed_commit = repository.head_commit or _head_commit(repository_path)
    latest_commit = get_remote_head(repository)
    return RepositoryRevisionStatus(
        repository_id=repository.id,
        branch=repository.branch,
        indexed_commit=indexed_commit,
        latest_commit=latest_commit,
        update_available=latest_commit != indexed_commit,
    )


def _clone_snapshot(
    repository: RepositoryMetadata,
    destination: Path,
) -> None:
    remote = _canonical_remote(repository)
    with tempfile.TemporaryDirectory(prefix="codeforge-git-config-") as raw_dir:
        config_dir = Path(raw_dir)
        subprocess.run(
            [
                "git",
                "-c",
                "credential.helper=",
                "-c",
                "http.followRedirects=false",
                "clone",
                "--bare",
                "--depth=1",
                "--single-branch",
                "--branch",
                repository.branch,
                "--no-tags",
                "--",
                remote,
                str(destination),
            ],
            capture_output=True,
            check=True,
            timeout=settings.import_timeout_seconds,
            env=_git_environment(config_dir),
            cwd=destination.parent,
        )
        if _directory_size(destination) > settings.max_repository_size_mb * 1024 * 1024:
            raise ValueError(
                f"Repository exceeds the {settings.max_repository_size_mb} MB import limit."
            )


def refresh_repository_snapshot(
    repository: RepositoryMetadata,
    repository_path: Path,
) -> RepositoryRefreshSummary:
    previous_commit = repository.head_commit or _head_commit(repository_path)
    remote_head = get_remote_head(repository)
    if remote_head == previous_commit:
        if repository.head_commit is None:
            repository.head_commit = previous_commit
            from app.services.repository_storage import save_repository

            save_repository(repository)
        return RepositoryRefreshSummary(
            repository_id=repository.id,
            previous_commit=previous_commit,
            current_commit=previous_commit,
            changed_files=0,
            deleted_files=0,
            unchanged_files=len(list_files(repository.id)),
            symbols_reindexed=0,
            search_documents_updated=0,
            embeddings_indexed=0,
            embedding_status="unchanged",
            warnings=[],
        )

    parent = repository_path.parent.resolve()
    if repository_path.resolve().parent != parent or repository_path.name != repository.id:
        raise ValueError("Repository path is outside the configured workspace.")

    warnings: list[str] = []
    with tempfile.TemporaryDirectory(
        dir=parent,
        prefix=f".{repository.id}-refresh-",
    ) as raw_stage:
        stage_root = Path(raw_stage)
        candidate = stage_root / "candidate.git"
        backup = stage_root / "previous.git"
        _clone_snapshot(repository, candidate)
        current_commit = _head_commit(candidate)
        if current_commit == previous_commit:
            return RepositoryRefreshSummary(
                repository_id=repository.id,
                previous_commit=previous_commit,
                current_commit=current_commit,
                changed_files=0,
                deleted_files=0,
                unchanged_files=len(list_files(repository.id)),
                symbols_reindexed=0,
                search_documents_updated=0,
                embeddings_indexed=0,
                embedding_status="unchanged",
                warnings=[],
            )

        staged_files = index_repository(repository.id, candidate)
        validate_repository_file_count(len(staged_files))
        total_files, languages = summarize_indexed_files(staged_files)
        refreshed = repository.model_copy(update={
            "head_commit": current_commit,
            "total_files": total_files,
            "languages": languages,
            "status": "imported",
        })

        previous_files = list_files(repository.id)
        previous_by_path = {file.path: file for file in previous_files}
        previous_paths = set(previous_by_path)
        next_paths = {file.path for file in staged_files}
        changed_paths = {
            file.path
            for file in staged_files
            if file.path not in previous_paths
            or previous_by_path[file.path].object_id != file.object_id
        }
        stale_qdrant_paths = sorted(
            (previous_paths - next_paths) | changed_paths
        )

        os.replace(repository_path, backup)
        try:
            os.replace(candidate, repository_path)
            changed_files, deleted_files, unchanged_files = apply_repository_refresh(
                refreshed,
                staged_files,
            )
            if not invalidate_graph(repository.id):
                warnings.append("Graph cache invalidation failed; the old revision key will not be served.")
        except Exception:
            if repository_path.exists():
                os.replace(repository_path, candidate)
            if backup.exists():
                os.replace(backup, repository_path)
            raise

    changed_readable = [
        file for file in changed_files if file.is_readable
    ]
    symbols_reindexed = 0
    search_documents_updated = 0
    embeddings_indexed = 0
    embedding_status = "not_configured"

    if stale_qdrant_paths:
        try:
            if qdrant_available():
                delete_qdrant_paths(repository.id, stale_qdrant_paths)
        except Exception as exc:
            warnings.append(f"Stale Qdrant points may remain: {exc}")

    if changed_files:
        try:
            index_repository_structure(
                repository.id,
                repository_path,
                changed_files,
            )
            for file in changed_files:
                structure = get_file_structure(repository.id, file.path)
                if structure is not None:
                    symbols_reindexed += len(structure.symbols)
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            warnings.append(f"Structure indexing failed: {exc}")

        try:
            search_summary = index_search_files(
                repository.id,
                repository_path,
                changed_readable,
            )
            search_documents_updated = search_summary.indexed_files
            if search_summary.skipped_files:
                warnings.append(
                    f"{search_summary.skipped_files} changed files were skipped by search indexing."
                )
        except (OSError, RuntimeError, subprocess.SubprocessError) as exc:
            warnings.append(f"Search indexing failed: {exc}")

        if settings.embedding_provider != "none":
            try:
                embedding_summary = index_embeddings(
                    repository.id,
                    repository_path,
                    changed_readable,
                )
                embeddings_indexed = embedding_summary.indexed_chunks
                if embedding_summary.more_chunks_available:
                    warnings.append(
                        "Embedding indexing has more chunks to process; "
                        "run embedding indexing again to continue."
                    )
                embedding_status = (
                    "updated"
                    if not embedding_summary.skipped_chunks
                    and not embedding_summary.more_chunks_available
                    else "partial"
                )
            except Exception as exc:
                embedding_status = "pending"
                warnings.append(f"Embedding indexing is pending: {exc}")

    return RepositoryRefreshSummary(
        repository_id=repository.id,
        previous_commit=previous_commit,
        current_commit=current_commit,
        changed_files=len(changed_files),
        deleted_files=deleted_files,
        unchanged_files=unchanged_files,
        symbols_reindexed=symbols_reindexed,
        search_documents_updated=search_documents_updated,
        embeddings_indexed=embeddings_indexed,
        embedding_status=embedding_status,
        warnings=warnings,
    )
