"""Repository intelligence API endpoints."""

import subprocess

from fastapi import APIRouter, HTTPException

from app.models.repository import (
    RepositoryImportRequest,
    RepositoryMetadata,
)
from app.services.repository_service import import_repository

router = APIRouter(
    prefix="/repositories",
    tags=["Repositories"],
)

repositories: dict[str, RepositoryMetadata] = {}


@router.get("", response_model=list[RepositoryMetadata])
def list_repositories():
    return list(repositories.values())


@router.post(
    "/import",
    response_model=RepositoryMetadata,
    status_code=201,
)
def import_repository_endpoint(request: RepositoryImportRequest):
    try:
        repository = import_repository(request.url)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(504, "Import timed out.") from exc
    except subprocess.CalledProcessError as exc:
        raise HTTPException(502, "Unable to import repository.") from exc

    repositories[repository.id] = repository
    return repository


@router.get("/{repository_id}", response_model=RepositoryMetadata)
def get_repository(repository_id: str):
    repository = repositories.get(repository_id)

    if repository is None:
        raise HTTPException(404, "Repository not found.")

    return repository
