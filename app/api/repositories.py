"""Repository intelligence API endpoints."""

import subprocess
from threading import Lock

from fastapi import APIRouter, HTTPException, Response

from app.core.config import settings
from app.models.repository import (
    RepositoryImportRequest,
    RepositoryMetadata,
)
from app.models.repository_refresh import (
    RepositoryRefreshSummary,
    RepositoryRevisionStatus,
)
from app.services.repository_service import (
    import_repository,
    validate_repository_url,
    WORKSPACE,
)
from app.services import repository_storage
from app.services.file_indexer import (
    index_repository,
    summarize_indexed_files,
)
from app.services.file_storage import save_files, list_files
from app.services.repository_refresh import (
    check_repository_revision,
    refresh_repository_snapshot,
)

router = APIRouter(
    prefix="/repositories",
    tags=["Repositories"],
)

import_lock = Lock()
refresh_lock = Lock()

@router.get("", response_model=list[RepositoryMetadata])
def list_repositories():
    return repository_storage.list_repositories()

@router.post(
    "/import",
    response_model=RepositoryMetadata,
    status_code=201,
)
def import_repository_endpoint(
    request: RepositoryImportRequest,
    response: Response,
):
    try:
        owner, name = validate_repository_url(request.url)

        canonical_url = f"https://github.com/{owner}/{name}"

        with import_lock:
            existing = repository_storage.get_repository_by_url(
                canonical_url
            )

            if existing is not None:
                repository_path = WORKSPACE / existing.id

                if repository_path.is_dir():
                    files = list_files(existing.id)
                    indexed_total, indexed_languages = (
                        summarize_indexed_files(files)
                    )

                    if (
                        indexed_total != existing.total_files
                        or indexed_languages != existing.languages
                    ):
                        files = index_repository(
                            existing.id,
                            repository_path,
                        )
                        save_files(existing.id, files)

                        indexed_total, indexed_languages = (
                            summarize_indexed_files(files)
                        )

                    if (
                        existing.total_files != indexed_total
                        or existing.languages != indexed_languages
                    ):
                        existing.total_files = indexed_total
                        existing.languages = indexed_languages
                        repository_storage.save_repository(existing)

                    response.status_code = 200
                    return existing

                raise HTTPException(
                    409,
                    "Existing repository data is unavailable.",
                )

            if len(repository_storage.list_repositories()) >= settings.max_repositories:
                raise HTTPException(
                    429,
                    "The workspace repository import limit has been reached.",
                )

            repository = import_repository(canonical_url)

            repository_path = WORKSPACE / repository.id

            files = index_repository(
                repository.id,
                repository_path,
            )
            repository.total_files, repository.languages = (
                summarize_indexed_files(files)
            )

            repository_storage.save_repository(repository)

            save_files(repository.id, files)

            return repository
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc

    except subprocess.TimeoutExpired as exc:
        raise HTTPException(
            504,
            "Import or indexing timed out.",
        ) from exc

    except subprocess.CalledProcessError as exc:
        raise HTTPException(
            502,
            "Unable to import or index repository.",
        ) from exc

@router.get("/{repository_id}", response_model=RepositoryMetadata)
def get_repository(repository_id: str):
    repository = repository_storage.get_repository(repository_id)

    if repository is None:
        raise HTTPException(404, "Repository not found.")

    return repository


def _require_refresh_repository(repository_id: str) -> RepositoryMetadata:
    if len(repository_id) != 32 or any(
        character not in "0123456789abcdef"
        for character in repository_id
    ):
        raise HTTPException(404, "Repository not found.")
    repository = repository_storage.get_repository(repository_id)
    if repository is None:
        raise HTTPException(404, "Repository not found.")
    return repository


@router.get(
    "/{repository_id}/refresh-status",
    response_model=RepositoryRevisionStatus,
)
def get_repository_refresh_status(repository_id: str):
    repository = _require_refresh_repository(repository_id)
    repository_path = WORKSPACE / repository.id
    if not repository_path.is_dir():
        raise HTTPException(404, "Local repository is unavailable.")
    try:
        return check_repository_revision(repository, repository_path)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(504, "Remote revision check timed out.") from exc
    except subprocess.CalledProcessError as exc:
        raise HTTPException(502, "Unable to check remote repository revision.") from exc
    except RuntimeError as exc:
        raise HTTPException(502, str(exc)) from exc


@router.post(
    "/{repository_id}/refresh",
    response_model=RepositoryRefreshSummary,
)
def refresh_repository_endpoint(repository_id: str):
    repository = _require_refresh_repository(repository_id)
    repository_path = WORKSPACE / repository.id
    if not repository_path.is_dir():
        raise HTTPException(404, "Local repository is unavailable.")

    if not refresh_lock.acquire(blocking=False):
        raise HTTPException(409, "Another repository refresh is in progress.")
    try:
        return refresh_repository_snapshot(repository, repository_path)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(504, "Repository refresh timed out.") from exc
    except subprocess.CalledProcessError as exc:
        raise HTTPException(502, "Unable to fetch or index repository revision.") from exc
    except RuntimeError as exc:
        raise HTTPException(502, str(exc)) from exc
    finally:
        refresh_lock.release()

