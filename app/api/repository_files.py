"""Read-only repository file explorer endpoints."""

import re
import subprocess
from time import perf_counter

from fastapi import APIRouter, HTTPException, Query

from app.core.config import settings
from app.models.code_structure import (
    FileStructure,
    StructureIndexSummary,
)
from app.models.repository_file import (
    RepositoryFile,
    FileContent,
)
from app.models.repository import RepositoryMetadata
from app.models.search import SearchResult, SearchSummary
from app.models.assistant import AssistantRequest, AssistantResponse
from app.models.workflow import WorkflowPlan, WorkflowRequest
from app.models.workflow_run import (
    WorkflowDecision,
    WorkflowRun,
    WorkflowRunRequest,
)
from app.models.agent_draft import AgentDraft, AgentDraftRequest
from app.models.ai import EmbeddingSummary, RAGResponse, ProviderStatus
from app.models.graph import GraphData
from app.services.repository_service import WORKSPACE
from app.services.repository_storage import get_repository
from app.services.file_storage import list_files, get_file
from app.services.file_reader import read_file_content
from app.services.search_indexer import (
    index_repository_search,
    search_repository,
)
from app.services.assistant_service import answer_repository_question
from app.services.workflow_service import create_workflow_plan
from app.services.workflow_storage import (
    create_workflow_run,
    decide_workflow_run,
    list_workflow_runs,
)
from app.services.embedding_indexer import (
    index_embeddings,
    retrieve_hybrid,
)
from app.services.ai_provider import (
    AIProviderError,
    ProviderSelectionError,
    ProviderUnavailableError,
)
from app.agents.rag_graph import run_rag_graph
from app.agents.workflow_graph import run_workflow_draft_graph
from app.services.code_parsing.registry import parser_registry
from app.services.graph_service import build_graph
from app.services.symbol_indexer import (
    index_file_structure,
    index_repository_structure,
)
from app.services.symbol_storage import get_file_structure

router = APIRouter(
    prefix="/repositories",
    tags=["Repository Files"],
)


def require_repository(repository_id: str) -> RepositoryMetadata:
    if not re.fullmatch(r"[0-9a-f]{32}", repository_id):
        raise HTTPException(404, "Repository not found.")

    repository = get_repository(repository_id)

    if repository is None:
        raise HTTPException(404, "Repository not found.")

    return repository


@router.get(
    "/{repository_id}/files",
    response_model=list[RepositoryFile],
)
def get_repository_files(repository_id: str):
    require_repository(repository_id)
    return list_files(repository_id)


@router.get(
    "/{repository_id}/content",
    response_model=FileContent,
)
def get_repository_file_content(
    repository_id: str,
    path: str = Query(min_length=1, max_length=4096),
):
    require_repository(repository_id)

    file = get_file(repository_id, path)

    if file is None:
        raise HTTPException(404, "File not found.")

    repository_path = WORKSPACE / repository_id

    if not repository_path.is_dir():
        raise HTTPException(
            404,
            "Local repository is unavailable.",
        )

    try:
        return read_file_content(
            repository_path,
            file,
        )
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(
            504,
            "File retrieval timed out.",
        ) from exc
    except subprocess.CalledProcessError as exc:
        raise HTTPException(
            502,
            "Unable to retrieve file content.",
        ) from exc


def build_file_structure(
    repository_id: str,
    file: RepositoryFile,
) -> FileStructure:
    can_index = file.is_readable and parser_registry.supports(
        file.language
    )
    stored = get_file_structure(repository_id, file.path)

    if stored is not None and stored.object_id == file.object_id:
        stored.can_index = can_index
        return stored

    if stored is not None:
        return FileStructure(
            repository_id=repository_id,
            path=file.path,
            object_id=file.object_id,
            language=file.language,
            status="stale",
            error="Stored symbols do not match the indexed file revision.",
            can_index=can_index,
        )

    if not file.is_readable:
        return FileStructure(
            repository_id=repository_id,
            path=file.path,
            object_id=file.object_id,
            language=file.language,
            status="skipped",
            error="This file is binary or exceeds the preview limit.",
            can_index=False,
        )

    if not parser_registry.supports(file.language):
        return FileStructure(
            repository_id=repository_id,
            path=file.path,
            object_id=file.object_id,
            language=file.language,
            status="unsupported",
            error=f"No parser is registered for {file.language}.",
            can_index=False,
        )

    return FileStructure(
        repository_id=repository_id,
        path=file.path,
        object_id=file.object_id,
        language=file.language,
        status="not_indexed",
        can_index=True,
    )


@router.get(
    "/{repository_id}/structure",
    response_model=FileStructure,
)
def get_repository_file_structure(
    repository_id: str,
    path: str = Query(min_length=1, max_length=4096),
):
    require_repository(repository_id)
    file = get_file(repository_id, path)

    if file is None:
        raise HTTPException(404, "File not found.")

    return build_file_structure(repository_id, file)


@router.post(
    "/{repository_id}/structure/index",
    response_model=FileStructure | StructureIndexSummary,
)
def index_repository_file_structure(
    repository_id: str,
    path: str | None = Query(default=None, min_length=1, max_length=4096),
):
    require_repository(repository_id)

    repository_path = WORKSPACE / repository_id
    if not repository_path.is_dir():
        raise HTTPException(
            404,
            "Local repository is unavailable.",
        )

    if path is not None:
        file = get_file(repository_id, path)
        if file is None:
            raise HTTPException(404, "File not found.")

        try:
            return index_file_structure(
                repository_id,
                repository_path,
                file,
            )
        except subprocess.TimeoutExpired as exc:
            raise HTTPException(
                504,
                "Structure indexing timed out.",
            ) from exc
        except subprocess.CalledProcessError as exc:
            raise HTTPException(
                502,
                "Unable to index repository structure.",
            ) from exc

    try:
        return index_repository_structure(
            repository_id,
            repository_path,
            list_files(repository_id),
        )
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(
            504,
            "Structure indexing timed out.",
        ) from exc
    except subprocess.CalledProcessError as exc:
        raise HTTPException(
            502,
            "Unable to index repository structure.",
        ) from exc


@router.post(
    "/{repository_id}/search/index",
    response_model=SearchSummary,
)
def index_repository_code_search(repository_id: str):
    require_repository(repository_id)

    repository_path = WORKSPACE / repository_id
    if not repository_path.is_dir():
        raise HTTPException(
            404,
            "Local repository is unavailable.",
        )

    try:
        return index_repository_search(
            repository_id,
            repository_path,
            list_files(repository_id),
        )
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(
            504,
            "Code search indexing timed out.",
        ) from exc
    except subprocess.CalledProcessError as exc:
        raise HTTPException(
            502,
            "Unable to index code search.",
        ) from exc


@router.get(
    "/{repository_id}/search",
    response_model=list[SearchResult],
)
def search_repository_code(
    repository_id: str,
    q: str = Query(min_length=2, max_length=200),
    limit: int = Query(default=20, ge=1, le=100),
):
    require_repository(repository_id)

    repository_path = WORKSPACE / repository_id
    if not repository_path.is_dir():
        raise HTTPException(
            404,
            "Local repository is unavailable.",
        )

    try:
        return search_repository(
            repository_id,
            repository_path,
            list_files(repository_id),
            q,
            limit,
        )
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(
            504,
            "Code search timed out.",
        ) from exc


@router.post(
    "/{repository_id}/assistant/query",
    response_model=AssistantResponse,
)
def query_repository_assistant(
    repository_id: str,
    request: AssistantRequest,
):
    require_repository(repository_id)

    repository_path = WORKSPACE / repository_id
    if not repository_path.is_dir():
        raise HTTPException(
            404,
            "Local repository is unavailable.",
        )

    try:
        return answer_repository_question(
            repository_id,
            repository_path,
            list_files(repository_id),
            request.message,
        )
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(
            504,
            "Repository assistant timed out.",
        ) from exc


@router.post(
    "/{repository_id}/workflow/plan",
    response_model=WorkflowPlan,
)
def create_repository_workflow_plan(
    repository_id: str,
    request: WorkflowRequest,
):
    require_repository(repository_id)

    repository_path = WORKSPACE / repository_id
    if not repository_path.is_dir():
        raise HTTPException(
            404,
            "Local repository is unavailable.",
        )

    try:
        return create_workflow_plan(
            repository_id,
            repository_path,
            list_files(repository_id),
            request,
        )
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(
            504,
            "Repository workflow timed out.",
        ) from exc


@router.post(
    "/{repository_id}/workflow/draft",
    response_model=AgentDraft,
)
def create_repository_agent_draft(
    repository_id: str,
    request: AgentDraftRequest,
):
    require_repository(repository_id)

    repository_path = WORKSPACE / repository_id
    if not repository_path.is_dir():
        raise HTTPException(404, "Local repository is unavailable.")

    try:
        return run_workflow_draft_graph(
            repository_id,
            repository_path,
            list_files(repository_id),
            request.kind,
            request.query,
        )
    except AIProviderError as exc:
        raise HTTPException(502, str(exc)) from exc


@router.post(
    "/{repository_id}/workflow/runs",
    response_model=WorkflowRun,
)
def create_repository_workflow_run(
    repository_id: str,
    request: WorkflowRunRequest,
):
    require_repository(repository_id)
    return create_workflow_run(repository_id, request)


@router.get(
    "/{repository_id}/workflow/runs",
    response_model=list[WorkflowRun],
)
def get_repository_workflow_runs(repository_id: str):
    require_repository(repository_id)
    return list_workflow_runs(repository_id)


@router.post(
    "/{repository_id}/workflow/runs/{run_id}/decision",
    response_model=WorkflowRun,
)
def decide_repository_workflow_run(
    repository_id: str,
    run_id: str,
    decision: WorkflowDecision,
):
    require_repository(repository_id)

    run = decide_workflow_run(run_id, decision.decision)
    if run is None or run.repository_id != repository_id:
        raise HTTPException(404, "Workflow run not found.")
    return run


@router.post(
    "/{repository_id}/embeddings/index",
    response_model=EmbeddingSummary,
)
def index_repository_embeddings(repository_id: str):
    require_repository(repository_id)

    repository_path = WORKSPACE / repository_id
    if not repository_path.is_dir():
        raise HTTPException(404, "Local repository is unavailable.")

    try:
        return index_embeddings(
            repository_id,
            repository_path,
            list_files(repository_id),
        )
    except AIProviderError as exc:
        raise HTTPException(502, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from exc
    except subprocess.TimeoutExpired as exc:
        raise HTTPException(504, "Embedding indexing timed out.") from exc


@router.post(
    "/{repository_id}/rag/query",
    response_model=RAGResponse,
)
def query_repository_rag(
    repository_id: str,
    request: AssistantRequest,
):
    require_repository(repository_id)

    repository_path = WORKSPACE / repository_id
    if not repository_path.is_dir():
        raise HTTPException(404, "Local repository is unavailable.")

    try:
        return run_rag_graph(
            repository_id,
            repository_path,
            list_files(repository_id),
            request.message,
            provider=request.provider,
        )
    except ProviderSelectionError as exc:
        raise HTTPException(422, str(exc)) from exc
    except ProviderUnavailableError as exc:
        raise HTTPException(409, str(exc)) from exc
    except AIProviderError as exc:
        raise HTTPException(502, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from exc


@router.post(
    "/{repository_id}/semantic-search",
    response_model=RAGResponse,
)
def semantic_search_repository(
    repository_id: str,
    request: AssistantRequest,
):
    require_repository(repository_id)

    repository_path = WORKSPACE / repository_id
    if not repository_path.is_dir():
        raise HTTPException(404, "Local repository is unavailable.")

    started_at = perf_counter()
    try:
        mode, citations = retrieve_hybrid(
            repository_id,
            repository_path,
            list_files(repository_id),
            request.message,
        )
    except AIProviderError as exc:
        raise HTTPException(502, str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(409, str(exc)) from exc

    return RAGResponse(
        repository_id=repository_id,
        answer=(
            "Retrieved semantic and keyword matches."
            if mode == "hybrid"
            else "Embedding retrieval is unavailable; showing lexical matches."
            if mode == "lexical"
            else "No repository evidence was retrieved."
        ),
        citations=citations,
        provider=settings.llm_provider,
        model=settings.llm_model,
        retrieval_mode=mode,
        retrieval_ms=round((perf_counter() - started_at) * 1000, 3),
    )


@router.get(
    "/{repository_id}/graph",
    response_model=GraphData,
)
def get_repository_graph(repository_id: str):
    require_repository(repository_id)

    repository_path = WORKSPACE / repository_id
    if not repository_path.is_dir():
        raise HTTPException(404, "Local repository is unavailable.")

    return build_graph(repository_id)
