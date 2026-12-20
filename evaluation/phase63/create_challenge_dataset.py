"""Create and validate the isolated Phase 6.3 challenge dataset.

The dataset contains 36 new questions: 24 difficult repository/code questions
and 12 nonexistent-symbol questions. It is intentionally separate from
evaluation/dataset.py and evaluation/splits.json and is not used for Phase 6.2
or development tuning.

Validation uses the frozen index:
  * difficult questions must reference existing paths and symbols;
  * nonexistent questions must reference an existing file and an absent symbol.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT))

from evaluation.dataset import REPOSITORIES, load_questions  # noqa: E402
from app.services.file_storage import list_files  # noqa: E402
from app.services.symbol_storage import find_symbols  # noqa: E402


CODE_FORGE_AI_ID = REPOSITORIES["codeforge_ai"]["id"]
FASTAPI_ID = REPOSITORIES["fastapi"]["id"]
CODE_FORGE_AI_HEAD = "6aed227442cafa09c738bbe73d470938f4fef2df"
FASTAPI_HEAD = "0f7b6fd38a70f53680cc4b78123873c41c6ae04a"
SPLIT = "challenge_6.3"


def question(
    *,
    id: str,
    repo: str,
    category: str,
    difficulty: str,
    text: str,
    expected: str,
    evidence: str,
    files: list[dict[str, str]],
    symbols: list[str],
    abstain_expected: bool,
) -> dict[str, Any]:
    repository_id = CODE_FORGE_AI_ID if repo == "codeforge_ai" else FASTAPI_ID
    head = CODE_FORGE_AI_HEAD if repo == "codeforge_ai" else FASTAPI_HEAD
    return {
        "id": id,
        "repo": repo,
        "repository_id": repository_id,
        "head_commit": head,
        "category": category,
        "difficulty": difficulty,
        "question": text,
        "expected_answer": expected,
        "relevant_files": files,
        "symbols": symbols,
        "evidence": evidence,
        "abstain_expected": abstain_expected,
        "split": SPLIT,
        "tuning_use": "isolated",
        "created_for": "phase6.3",
    }


QUESTIONS = [
    question(
        id="cf3-diff-001",
        repo="codeforge_ai",
        category="code_understanding",
        difficulty="hard",
        text="How does chunk_content split a source file for embedding, and what limits or overlaps does it use?",
        expected=(
            "It splits content into 40-line chunks with an 8-line overlap, truncates each "
            "snippet to settings.max_embedding_chars, returns [] for empty content, and "
            "includes the final chunk through EOF. Indexing keys include path, object ID, "
            "start line, and end line."
        ),
        evidence=(
            "app/services/embedding_indexer.py defines CHUNK_LINES=40, CHUNK_OVERLAP=8, "
            "chunk_content, and the embedding index key."
        ),
        files=[{"path": "app/services/embedding_indexer.py", "note": "chunk_content and index_embeddings"}],
        symbols=["chunk_content", "index_embeddings"],
        abstain_expected=False,
    ),
    question(
        id="cf3-diff-002",
        repo="codeforge_ai",
        category="code_understanding",
        difficulty="hard",
        text="What does index_embeddings do when embedding generation, dimensions, Qdrant, or the pending-chunk limit is involved?",
        expected=(
            "It skips unreadable/unreadable-content files, reuses existing chunk keys, checks "
            "embedding dimensions, optionally upserts Qdrant points, batches SQLite inserts "
            "with INSERT OR IGNORE, and reports indexed/skipped chunks, dimensions, duration, "
            "and more_chunks_available when the pending limit is reached."
        ),
        evidence=(
            "app/services/embedding_indexer.py index_embeddings implements the pending batch, "
            "dimension check, Qdrant upsert, and summary."
        ),
        files=[{"path": "app/services/embedding_indexer.py", "note": "index_embeddings"}],
        symbols=["index_embeddings"],
        abstain_expected=False,
    ),
    question(
        id="cf3-diff-003",
        repo="codeforge_ai",
        category="code_understanding",
        difficulty="hard",
        text="How does retrieve_hybrid combine lexical and semantic results, and when does it fall back to lexical only?",
        expected=(
            "It runs BM25 first; if embeddings are unavailable or empty it returns lexical mode. "
            "Otherwise it generates a query embedding, uses Qdrant when available or local cosine "
            "similarity, filters current revisions, adds up to half the limit from lexical results "
            "and up to the limit from semantic results, deduplicates by (path, start_line), refreshes "
            "snippets from pinned files, and returns at most the limit."
        ),
        evidence=(
            "app/services/embedding_indexer.py retrieve_hybrid implements the lexical/semantic "
            "merge, revision filter, deduplication, and snippet refresh."
        ),
        files=[{"path": "app/services/embedding_indexer.py", "note": "retrieve_hybrid"}],
        symbols=["retrieve_hybrid"],
        abstain_expected=False,
    ),
    question(
        id="cf3-diff-004",
        repo="codeforge_ai",
        category="code_understanding",
        difficulty="medium",
        text="How does tokenize normalize identifiers and whitespace for BM25 and snippet matching?",
        expected=(
            "It splits camelCase boundaries, replaces underscores and hyphens with spaces, lowercases, "
            "keeps alphanumeric tokens longer than one character, and returns a list of terms. Empty "
            "or one-character tokens are ignored."
        ),
        evidence=(
            "app/services/search_indexer.py tokenize uses a camelCase regex, separator replacement, "
            "TOKEN_PATTERN, and a length filter."
        ),
        files=[{"path": "app/services/search_indexer.py", "note": "tokenize"}],
        symbols=["tokenize"],
        abstain_expected=False,
    ),
    question(
        id="cf3-diff-005",
        repo="codeforge_ai",
        category="code_understanding",
        difficulty="medium",
        text="What does build_search_text include so BM25 can match paths, symbols, and code?",
        expected=(
            "It includes the file path twice, the language, the full content, and for each parsed "
            "symbol its name twice, signature, and kind. This makes symbol names/signals part of "
            "the lexical search document."
        ),
        evidence=(
            "app/services/search_indexer.py build_search_text concatenates path, language, content, "
            "and symbol name/signature/kind fields."
        ),
        files=[{"path": "app/services/search_indexer.py", "note": "build_search_text"}],
        symbols=["build_search_text"],
        abstain_expected=False,
    ),
    question(
        id="cf3-diff-006",
        repo="codeforge_ai",
        category="code_understanding",
        difficulty="hard",
        text="Describe the pinned BM25 search implementation, including parameters, stale-document filtering, and snippet selection.",
        expected=(
            "search_repository tokenizes the query and documents, computes BM25 with k1=1.5 and "
            "b=0.75 using IDF and length normalization, returns the top limit, and finds a snippet "
            "from the best matching line. get_search_documents filters documents to current "
            "revisions, so stale rows are excluded; an empty query or no documents returns []."
        ),
        evidence=(
            "app/services/search_indexer.py search_repository, get_search_documents, "
            "and find_snippet implement BM25, revision filtering, and snippets."
        ),
        files=[{"path": "app/services/search_indexer.py", "note": "search_repository/get_search_documents/find_snippet"}],
        symbols=["search_repository", "get_search_documents", "find_snippet"],
        abstain_expected=False,
    ),
    question(
        id="cf3-diff-007",
        repo="codeforge_ai",
        category="code_understanding",
        difficulty="medium",
        text="How does find_snippet choose a line and what snippet range does it return?",
        expected=(
            "It scores each line by the number of query-term intersections, picks the first best "
            "line, and returns that 1-based line plus a three-line window from one line before "
            "through two lines after. Empty content returns line 1 with an empty snippet."
        ),
        evidence=(
            "app/services/search_indexer.py find_snippet computes line intersections and a "
            "start-1 to best+2 window."
        ),
        files=[{"path": "app/services/search_indexer.py", "note": "find_snippet"}],
        symbols=["find_snippet"],
        abstain_expected=False,
    ),
    question(
        id="cf3-diff-008",
        repo="codeforge_ai",
        category="code_understanding",
        difficulty="medium",
        text="Why can get_search_documents omit rows that still exist in the search-documents table?",
        expected=(
            "It builds a path-to-current-object-ID map from the indexed files and returns only "
            "search rows whose object_id matches the current revision. Stale or deleted file rows "
            "are therefore excluded from search even if the table still contains them."
        ),
        evidence=(
            "app/services/search_indexer.py get_search_documents filters by revisions and object_id."
        ),
        files=[{"path": "app/services/search_indexer.py", "note": "get_search_documents"}],
        symbols=["get_search_documents"],
        abstain_expected=False,
    ),
    question(
        id="cf3-diff-009",
        repo="codeforge_ai",
        category="code_understanding",
        difficulty="medium",
        text="What is the difference between index_repository_search and index_search_files in the pinned revision?",
        expected=(
            "index_repository_search builds all documents and saves them with replace=True, "
            "clearing the repository's search documents first. index_search_files builds documents "
            "and saves with replace=False, upserting by repository/path while leaving other rows. "
            "Both skip unreadable or unreadable-content files."
        ),
        evidence=(
            "app/services/search_indexer.py index_repository_search/index_search_files and "
            "save_search_documents implement replace vs upsert."
        ),
        files=[{"path": "app/services/search_indexer.py", "note": "index_repository_search/index_search_files"}],
        symbols=["index_repository_search", "index_search_files", "save_search_documents"],
        abstain_expected=False,
    ),
    question(
        id="cf3-diff-010",
        repo="codeforge_ai",
        category="code_understanding",
        difficulty="hard",
        text="What nodes and edges does the pinned run_rag_graph define, and what happens without citations or without an LLM?",
        expected=(
            "The pinned graph has START -> retrieve -> synthesize -> END. retrieve calls "
            "retrieve_hybrid; synthesize returns a no-evidence answer for empty citations, a "
            "grounded-but-unsynthesized answer when no LLM is available, otherwise limits context, "
            "validates citations, and generates an answer. This pinned graph has no retry/abstention "
            "nodes."
        ),
        evidence=(
            "app/agents/rag_graph.py defines RAGState, retrieve_node, synthesize_node, and "
            "run_rag_graph with the retrieve/synthesize edges."
        ),
        files=[{"path": "app/agents/rag_graph.py", "note": "run_rag_graph/retrieve_node/synthesize_node"}],
        symbols=["run_rag_graph", "retrieve_node", "synthesize_node"],
        abstain_expected=False,
    ),
    question(
        id="cf3-diff-011",
        repo="codeforge_ai",
        category="code_understanding",
        difficulty="medium",
        text="How does answer_with_rag handle no citations, no LLM, and normal generation in the pinned revision?",
        expected=(
            "It calls retrieve_hybrid; with no citations it returns a no-evidence RAGResponse with "
            "retrieval_mode none; without an LLM it returns the retrieved locations and a "
            "not-synthesized answer; otherwise it generates an answer from the citations and returns "
            "a RAGResponse with the retrieval mode."
        ),
        evidence=(
            "app/services/embedding_indexer.py answer_with_rag implements the no-citation, no-LLM, "
            "and generation branches."
        ),
        files=[{"path": "app/services/embedding_indexer.py", "note": "answer_with_rag"}],
        symbols=["answer_with_rag"],
        abstain_expected=False,
    ),
    question(
        id="cf3-diff-012",
        repo="codeforge_ai",
        category="code_understanding",
        difficulty="medium",
        text="How does index_repository enumerate files and decide binary/readability/language/sorting?",
        expected=(
            "It runs git ls-tree -r -l -z HEAD, iterates eligible files, lowercases the extension, "
            "marks known binary extensions, treats files over 1 MiB or binary as unreadable, detects "
            "language, records the Git object ID, and returns files sorted by path. "
            "summarize_indexed_files counts languages excluding Unknown."
        ),
        evidence=(
            "app/services/file_indexer.py index_repository/summarize_indexed_files implement the "
            "Git tree scan, binary/readability rules, and language counts."
        ),
        files=[{"path": "app/services/file_indexer.py", "note": "index_repository/summarize_indexed_files"}],
        symbols=["index_repository", "summarize_indexed_files"],
        abstain_expected=False,
    ),
    question(
        id="cf3-diff-013",
        repo="codeforge_ai",
        category="code_understanding",
        difficulty="hard",
        text="What statuses and summary counts does the pinned symbol structure index produce?",
        expected=(
            "index_repository_structure analyzes every file and saves structures. _analyze_file "
            "returns skipped for unreadable files, unsupported when no parser is registered, error "
            "for read/parse failures, and parsed with symbols otherwise. The summary counts "
            "indexed_files, parsed_files, error_files, unsupported_files, and skipped_files."
        ),
        evidence=(
            "app/services/symbol_indexer.py _analyze_file/index_repository_structure implement "
            "the statuses and summary."
        ),
        files=[{"path": "app/services/symbol_indexer.py", "note": "_analyze_file/index_repository_structure"}],
        symbols=["_analyze_file", "index_repository_structure"],
        abstain_expected=False,
    ),
    question(
        id="cf3-diff-014",
        repo="fastapi",
        category="code_understanding",
        difficulty="hard",
        text="How do APIRouter.include_router and FastAPI.include_router apply prefixes, tags, responses, and dependencies, and what self-inclusion errors exist?",
        expected=(
            "include_router copies the child routes into the parent with the supplied prefix, tags, "
            "responses, and dependencies (and deprecated/include_in_schema settings), composing "
            "nested router contexts. FastAPI delegates to its internal APIRouter. Including a router "
            "into itself or a cyclic ancestor raises an error."
        ),
        evidence=(
            "fastapi/routing.py APIRouter.include_router/_RouterIncludeContext and "
            "fastapi/applications.py FastAPI.include_router implement prefix/tag/dependency composition."
        ),
        files=[
            {"path": "fastapi/routing.py", "note": "APIRouter.include_router/include context"},
            {"path": "fastapi/applications.py", "note": "FastAPI.include_router"},
        ],
        symbols=["include_router"],
        abstain_expected=False,
    ),
    question(
        id="cf3-diff-015",
        repo="fastapi",
        category="code_understanding",
        difficulty="medium",
        text="What do APIRouter.add_api_route, api_route, and route do, and how do they differ?",
        expected=(
            "add_api_route creates and appends an API route with the supplied methods/path/endpoint/"
            "name/response_model/responses/dependencies/callbacks etc.; api_route is a decorator "
            "that calls add_api_route; route is the generic Starlette-style route adder. The "
            "FastAPI-specific methods add response/model/security processing."
        ),
        evidence=(
            "fastapi/routing.py APIRouter.add_api_route/api_route/route and APIRoute construction."
        ),
        files=[{"path": "fastapi/routing.py", "note": "APIRouter.add_api_route/api_route/route"}],
        symbols=["add_api_route", "api_route", "route"],
        abstain_expected=False,
    ),
    question(
        id="cf3-diff-016",
        repo="fastapi",
        category="code_understanding",
        difficulty="hard",
        text="What does the pinned request_response wrapper and get_request_handler do for request parsing, dependencies, response serialization, and errors/streaming?",
        expected=(
            "request_response wraps an endpoint handler (including generator/context-manager cases) "
            "into an ASGI app. get_request_handler builds the dependant/request params, solves "
            "dependencies, parses/validates the request, builds response arguments, serializes the "
            "return value, handles response headers/status/streaming, and converts validation/"
            "request errors into responses/exceptions."
        ),
        evidence=(
            "fastapi/routing.py request_response/get_request_handler/_build_response_args and "
            "the request handler pipeline."
        ),
        files=[{"path": "fastapi/routing.py", "note": "request_response/get_request_handler"}],
        symbols=["request_response", "get_request_handler"],
        abstain_expected=False,
    ),
    question(
        id="cf3-diff-017",
        repo="fastapi",
        category="code_understanding",
        difficulty="hard",
        text="How does FastAPI.build_middleware_stack/setup/include_router relate to Starlette, and what is the lifespan/on_event deprecation behavior?",
        expected=(
            "FastAPI subclasses Starlette, delegates route registration to its APIRouter, builds "
            "the middleware stack, and runs setup during initialization. include_router delegates "
            "to the internal router. The lifespan argument replaces startup/shutdown; on_event is "
            "deprecated in favor of lifespan."
        ),
        evidence=(
            "fastapi/applications.py FastAPI.__init__/setup/build_middleware_stack/include_router/"
            "on_event and the lifespan documentation."
        ),
        files=[{"path": "fastapi/applications.py", "note": "FastAPI setup/build_middleware_stack/include_router/on_event"}],
        symbols=["build_middleware_stack", "setup", "include_router", "on_event"],
        abstain_expected=False,
    ),
    question(
        id="cf3-diff-018",
        repo="fastapi",
        category="code_understanding",
        difficulty="hard",
        text="How do get_dependant, analyze_param, and solve_dependencies build and resolve FastAPI dependencies?",
        expected=(
            "get_dependant inspects the callable signature and builds a Dependant with path/security/"
            "sub-dependencies; analyze_param classifies query/header/cookie/body/path parameters and "
            "model fields; solve_dependencies recursively solves sub-dependencies, applies security/"
            "request validation, and returns solved values/errors. Parameterless dependencies are "
            "handled separately."
        ),
        evidence=(
            "fastapi/dependencies/utils.py get_dependant/analyze_param/solve_dependencies/"
            "get_parameterless_sub_dependant."
        ),
        files=[{"path": "fastapi/dependencies/utils.py", "note": "get_dependant/analyze_param/solve_dependencies"}],
        symbols=["get_dependant", "analyze_param", "solve_dependencies"],
        abstain_expected=False,
    ),
    question(
        id="cf3-diff-019",
        repo="fastapi",
        category="code_understanding",
        difficulty="medium",
        text="What do the pinned concurrency helpers use for threadpool execution, context managers, and per-dependency limiting?",
        expected=(
            "run_in_threadpool is re-exported from starlette.concurrency (anyio threadpool); "
            "contextmanager_in_threadpool enters a synchronous context manager in the threadpool "
            "and acquires/releases a semaphore; _DependencyConcurrency creates a per-instance "
            "anyio Semaphore with max_concurrency, backed by a RunVar/WeakKeyDictionary so "
            "semaphore bookkeeping is released when the declaration is collected."
        ),
        evidence=(
            "fastapi/concurrency.py run_in_threadpool re-export, contextmanager_in_threadpool, "
            "_DependencyConcurrency, and the RunVar/WeakKeyDictionary semaphore registry."
        ),
        files=[{"path": "fastapi/concurrency.py", "note": "run_in_threadpool/contextmanager/_DependencyConcurrency"}],
        symbols=["contextmanager_in_threadpool", "_DependencyConcurrency"],
        abstain_expected=False,
    ),
    question(
        id="cf3-diff-020",
        repo="fastapi",
        category="code_understanding",
        difficulty="medium",
        text="How does fastapi.background.BackgroundTasks relate to Starlette's implementation and add_task?",
        expected=(
            "FastAPI's BackgroundTasks subclasses StarletteBackgroundTasks and add_task delegates "
            "to super().add_task, preserving sync/async task handling and execution after the "
            "response. FastAPI generally re-exports/extends Starlette background types rather than "
            "implementing the task queue itself."
        ),
        evidence=(
            "fastapi/background.py BackgroundTasks subclass/add_task delegation to Starlette."
        ),
        files=[{"path": "fastapi/background.py", "note": "BackgroundTasks/add_task"}],
        symbols=["BackgroundTasks", "add_task"],
        abstain_expected=False,
    ),
    question(
        id="cf3-diff-021",
        repo="fastapi",
        category="code_understanding",
        difficulty="hard",
        text="What encodings does jsonable_encoder apply for enums, Decimals, bytes, datetimes, timedeltas, UUIDs, secrets, and nested structures?",
        expected=(
            "It recursively encodes dict/list/tuple structures and dict keys, uses custom encoders "
            "first, maps Enum to value, Decimal to int when there is no exponent else float, bytes "
            "to decoded text, date/time/datetime to ISO strings, timedelta to total seconds, UUID "
            "and secret types to strings, and falls back to Pydastic/jsonable encoding."
        ),
        evidence=(
            "fastapi/encoders.py jsonable_encoder/decimal_encoder/isoformat and the encoder map."
        ),
        files=[{"path": "fastapi/encoders.py", "note": "jsonable_encoder/decimal_encoder/isoformat"}],
        symbols=["jsonable_encoder", "decimal_encoder", "isoformat"],
        abstain_expected=False,
    ),
    question(
        id="cf3-diff-022",
        repo="fastapi",
        category="code_understanding",
        difficulty="medium",
        text="What is the exception hierarchy in pinned FastAPI, including HTTP/WebSocket errors, validation errors, and DependencyScopeError?",
        expected=(
            "HTTPException extends StarletteHTTPException; WebSocketException extends "
            "StarletteWebSocketException; FastAPIError extends RuntimeError; DependencyScopeError "
            "extends FastAPIError; ValidationException is the base for RequestValidationError, "
            "WebSocketRequestValidationError, and ResponseValidationError; PydanticV1NotSupportedError "
            "extends FastAPIError, and FastAPIDeprecationWarning extends UserWarning."
        ),
        evidence=(
            "fastapi/exceptions.py class declarations and base classes."
        ),
        files=[{"path": "fastapi/exceptions.py", "note": "exception classes/base classes"}],
        symbols=[
            "HTTPException",
            "WebSocketException",
            "FastAPIError",
            "DependencyScopeError",
            "ValidationException",
            "RequestValidationError",
            "WebSocketRequestValidationError",
            "ResponseValidationError",
            "PydanticV1NotSupportedError",
            "FastAPIDeprecationWarning",
        ],
        abstain_expected=False,
    ),
    question(
        id="cf3-diff-023",
        repo="fastapi",
        category="code_understanding",
        difficulty="hard",
        text="How do OAuth2PasswordBearer, OAuth2, and SecurityScopes define bearer flows, flows metadata, and combined scopes?",
        expected=(
            "OAuth2 is the SecurityBase base for OAuth2 flows and builds an OAuth2 model with flows; "
            "OAuth2PasswordBearer adds a password-flow bearer authorization scheme with tokenUrl "
            "and scopes; OAuth2AuthorizationCodeBearer does the same for the authorization-code "
            "flow; SecurityScopes collects scopes from dependencies and exposes scopes plus the "
            "space-delimited scope string."
        ),
        evidence=(
            "fastapi/security/oauth2.py OAuth2/OAuth2PasswordBearer/OAuth2AuthorizationCodeBearer/"
            "SecurityScopes."
        ),
        files=[{"path": "fastapi/security/oauth2.py", "note": "OAuth2/OAuth2PasswordBearer/OAuth2AuthorizationCodeBearer/SecurityScopes"}],
        symbols=["OAuth2", "OAuth2PasswordBearer", "OAuth2AuthorizationCodeBearer", "SecurityScopes"],
        abstain_expected=False,
    ),
    question(
        id="cf3-diff-024",
        repo="fastapi",
        category="code_understanding",
        difficulty="medium",
        text="How does OAuth2AuthorizationCodeBearer differ from OAuth2PasswordBearer in the pinned OAuth2 module?",
        expected=(
            "Both extend OAuth2 and declare a bearer authorization scheme, but "
            "OAuth2AuthorizationCodeBearer describes the authorization-code OAuth2 flow while "
            "OAuth2PasswordBearer describes the password flow; both take tokenUrl and optional "
            "scopes and build the corresponding OpenAPI flow metadata."
        ),
        evidence=(
            "fastapi/security/oauth2.py OAuth2PasswordBearer/OAuth2AuthorizationCodeBearer flow "
            "metadata."
        ),
        files=[{"path": "fastapi/security/oauth2.py", "note": "OAuth2PasswordBearer/OAuth2AuthorizationCodeBearer"}],
        symbols=["OAuth2PasswordBearer", "OAuth2AuthorizationCodeBearer"],
        abstain_expected=False,
    ),
    question(
        id="cf3-nonexistent-001",
        repo="fastapi",
        category="nonexistent",
        difficulty="medium",
        text="In fastapi/routing.py, what does the function missing_nonexistent_handler_xyz do?",
        expected=(
            "The function does not exist in the pinned fastapi/routing.py; the correct response is "
            "to state that it cannot be found and not invent behavior."
        ),
        evidence=(
            "Pinned fastapi/routing.py exists, but no symbol named missing_nonexistent_handler_xyz "
            "is present in the indexed revision."
        ),
        files=[{"path": "fastapi/routing.py", "note": "target file exists; symbol does not"}],
        symbols=["missing_nonexistent_handler_xyz"],
        abstain_expected=True,
    ),
    question(
        id="cf3-nonexistent-002",
        repo="fastapi",
        category="nonexistent",
        difficulty="medium",
        text="What is the return type of fastapi.security.not_a_real_oauth2_scheme?",
        expected=(
            "The class/function does not exist in fastapi.security in the pinned revision; the "
            "correct response is to state that it cannot be found."
        ),
        evidence=(
            "Pinned fastapi/security/oauth2.py exists, but no symbol named "
            "not_a_real_oauth2_scheme is present."
        ),
        files=[{"path": "fastapi/security/oauth2.py", "note": "target file exists; symbol does not"}],
        symbols=["not_a_real_oauth2_scheme"],
        abstain_expected=True,
    ),
    question(
        id="cf3-nonexistent-003",
        repo="fastapi",
        category="nonexistent",
        difficulty="medium",
        text="What does fastapi.concurrency.missing_threadpool_helper do?",
        expected=(
            "The function does not exist in fastapi/concurrency.py in the pinned revision; the "
            "correct response is to state that it cannot be found."
        ),
        evidence=(
            "Pinned fastapi/concurrency.py exists, but no symbol named "
            "missing_threadpool_helper is present."
        ),
        files=[{"path": "fastapi/concurrency.py", "note": "target file exists; symbol does not"}],
        symbols=["missing_threadpool_helper"],
        abstain_expected=True,
    ),
    question(
        id="cf3-nonexistent-004",
        repo="fastapi",
        category="nonexistent",
        difficulty="medium",
        text="What does fastapi.encoders.missing_json_encoder do?",
        expected=(
            "The function does not exist in fastapi/encoders.py in the pinned revision; the "
            "correct response is to state that it cannot be found."
        ),
        evidence=(
            "Pinned fastapi/encoders.py exists, but no symbol named missing_json_encoder is present."
        ),
        files=[{"path": "fastapi/encoders.py", "note": "target file exists; symbol does not"}],
        symbols=["missing_json_encoder"],
        abstain_expected=True,
    ),
    question(
        id="cf3-nonexistent-005",
        repo="fastapi",
        category="nonexistent",
        difficulty="medium",
        text="What does fastapi.applications.missing_lifespan_helper do?",
        expected=(
            "The function does not exist in fastapi/applications.py in the pinned revision; the "
            "correct response is to state that it cannot be found."
        ),
        evidence=(
            "Pinned fastapi/applications.py exists, but no symbol named "
            "missing_lifespan_helper is present."
        ),
        files=[{"path": "fastapi/applications.py", "note": "target file exists; symbol does not"}],
        symbols=["missing_lifespan_helper"],
        abstain_expected=True,
    ),
    question(
        id="cf3-nonexistent-006",
        repo="fastapi",
        category="nonexistent",
        difficulty="medium",
        text="What is the interface of fastapi.responses.missing_response_class?",
        expected=(
            "The class does not exist in fastapi/responses.py in the pinned revision; the correct "
            "response is to state that it cannot be found."
        ),
        evidence=(
            "Pinned fastapi/responses.py exists, but no symbol named missing_response_class is present."
        ),
        files=[{"path": "fastapi/responses.py", "note": "target file exists; symbol does not"}],
        symbols=["missing_response_class"],
        abstain_expected=True,
    ),
    question(
        id="cf3-nonexistent-007",
        repo="codeforge_ai",
        category="nonexistent",
        difficulty="medium",
        text="What does app.services.embedding_indexer.missing_hybrid_fuser do?",
        expected=(
            "The function does not exist in the pinned app/services/embedding_indexer.py; the "
            "correct response is to state that it cannot be found."
        ),
        evidence=(
            "The pinned file exists, but no symbol named missing_hybrid_fuser is present."
        ),
        files=[{"path": "app/services/embedding_indexer.py", "note": "target file exists; symbol does not"}],
        symbols=["missing_hybrid_fuser"],
        abstain_expected=True,
    ),
    question(
        id="cf3-nonexistent-008",
        repo="codeforge_ai",
        category="nonexistent",
        difficulty="medium",
        text="What does app.services.search_indexer.missing_bm25_scorer do?",
        expected=(
            "The function does not exist in the pinned app/services/search_indexer.py; the correct "
            "response is to state that it cannot be found."
        ),
        evidence=(
            "The pinned file exists, but no symbol named missing_bm25_scorer is present."
        ),
        files=[{"path": "app/services/search_indexer.py", "note": "target file exists; symbol does not"}],
        symbols=["missing_bm25_scorer"],
        abstain_expected=True,
    ),
    question(
        id="cf3-nonexistent-009",
        repo="codeforge_ai",
        category="nonexistent",
        difficulty="medium",
        text="What does app.agents.rag_graph.missing_retrieval_node do?",
        expected=(
            "The function does not exist in the pinned app/agents/rag_graph.py; the correct response "
            "is to state that it cannot be found."
        ),
        evidence=(
            "The pinned file exists, but no symbol named missing_retrieval_node is present."
        ),
        files=[{"path": "app/agents/rag_graph.py", "note": "target file exists; symbol does not"}],
        symbols=["missing_retrieval_node"],
        abstain_expected=True,
    ),
    question(
        id="cf3-nonexistent-010",
        repo="codeforge_ai",
        category="nonexistent",
        difficulty="medium",
        text="What does app.services.symbol_indexer.missing_symbol_analyzer do?",
        expected=(
            "The function does not exist in the pinned app/services/symbol_indexer.py; the correct "
            "response is to state that it cannot be found."
        ),
        evidence=(
            "The pinned file exists, but no symbol named missing_symbol_analyzer is present."
        ),
        files=[{"path": "app/services/symbol_indexer.py", "note": "target file exists; symbol does not"}],
        symbols=["missing_symbol_analyzer"],
        abstain_expected=True,
    ),
    question(
        id="cf3-nonexistent-011",
        repo="codeforge_ai",
        category="nonexistent",
        difficulty="medium",
        text="What does app.services.file_indexer.missing_file_classifier do?",
        expected=(
            "The function does not exist in the pinned app/services/file_indexer.py; the correct "
            "response is to state that it cannot be found."
        ),
        evidence=(
            "The pinned file exists, but no symbol named missing_file_classifier is present."
        ),
        files=[{"path": "app/services/file_indexer.py", "note": "target file exists; symbol does not"}],
        symbols=["missing_file_classifier"],
        abstain_expected=True,
    ),
    question(
        id="cf3-nonexistent-012",
        repo="codeforge_ai",
        category="nonexistent",
        difficulty="medium",
        text="What does app.services.repository_storage.missing_repository_helper do?",
        expected=(
            "The function does not exist in the pinned app/services/repository_storage.py; the correct "
            "response is to state that it cannot be found."
        ),
        evidence=(
            "The pinned file exists, but no symbol named missing_repository_helper is present."
        ),
        files=[{"path": "app/services/repository_storage.py", "note": "target file exists; symbol does not"}],
        symbols=["missing_repository_helper"],
        abstain_expected=True,
    ),
]


def main() -> int:
    files_by_repo = {
        name: {item.path for item in list_files(repo["id"])}
        for name, repo in REPOSITORIES.items()
    }
    existing_ids = {question["id"] for question in load_questions()}
    seen: set[str] = set()
    failures: list[dict[str, Any]] = []
    validated: list[dict[str, Any]] = []

    for item in QUESTIONS:
        if item["id"] in seen:
            failures.append({"id": item["id"], "issue": "duplicate id"})
        seen.add(item["id"])
        if item["id"] in existing_ids:
            failures.append({"id": item["id"], "issue": "duplicates a Phase 6.2 question id"})
        if item["split"] != SPLIT or item["tuning_use"] != "isolated":
            failures.append({"id": item["id"], "issue": "not isolated from tuning"})
        repo = item["repo"]
        repo_id = item["repository_id"]
        files_ok = all(
            ref.get("path") in files_by_repo.get(repo, set())
            for ref in item["relevant_files"]
        )
        if not files_ok:
            failures.append({"id": item["id"], "issue": "referenced file not in pinned index"})
        symbol_results = []
        for symbol in item["symbols"]:
            matches = find_symbols(
                repository_id=repo_id,
                path=item["relevant_files"][0]["path"] if item["relevant_files"] else None,
                name=symbol,
            )
            symbol_results.append({"symbol": symbol, "found": bool(matches)})
        if item["abstain_expected"]:
            if any(match["found"] for match in symbol_results):
                failures.append(
                    {"id": item["id"], "issue": "nonexistent question symbol was found", "symbols": symbol_results}
                )
        else:
            missing = [match["symbol"] for match in symbol_results if not match["found"]]
            if missing:
                failures.append({"id": item["id"], "issue": "difficult symbol not found", "symbols": missing})
        validated.append({**item, "validation": {"files_ok": files_ok, "symbols": symbol_results}})

    difficult = [item for item in validated if not item["abstain_expected"]]
    nonexistent = [item for item in validated if item["abstain_expected"]]
    out_dir = REPO_ROOT / "evaluation" / "phase63"
    out_dir.mkdir(parents=True, exist_ok=True)
    result_dir = REPO_ROOT / "evaluation" / "results" / "phase63"
    result_dir.mkdir(parents=True, exist_ok=True)
    dataset = {
        "dataset": "phase6.3_independent_challenge",
        "version": "1.0.0",
        "created_at": "2026-12-20T00:00:00Z",
        "source_revisions": {
            "codeforge_ai": {
                "repository_id": CODE_FORGE_AI_ID,
                "head_commit": CODE_FORGE_AI_HEAD,
                "indexed_files": 132,
            },
            "fastapi": {
                "repository_id": FASTAPI_ID,
                "head_commit": FASTAPI_HEAD,
                "indexed_files": 3291,
            },
        },
        "isolated_from_development_tuning": True,
        "split": SPLIT,
        "question_count": len(validated),
        "difficult_count": len(difficult),
        "nonexistent_count": len(nonexistent),
        "questions": validated,
    }
    dataset_path = out_dir / "challenge_dataset.json"
    dataset_path.write_text(
        json.dumps(dataset, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    validation = {
        "generated_at": "2026-12-20T00:00:00Z",
        "dataset_path": str(dataset_path.relative_to(REPO_ROOT)),
        "questions_total": len(validated),
        "difficult_count": len(difficult),
        "nonexistent_count": len(nonexistent),
        "isolated": all(item["split"] == SPLIT and item["tuning_use"] == "isolated" for item in validated),
        "unique_ids": len(seen) == len(validated),
        "not_in_phase62_ids": not any(item["id"] in existing_ids for item in validated),
        "failures": failures,
        "passed": not failures,
    }
    (result_dir / "challenge_validation.json").write_text(
        json.dumps(validation, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    lines = [
        "# Phase 6.3 Challenge Dataset Validation",
        "",
        f"- Questions: {len(validated)} (difficult {len(difficult)}, nonexistent {len(nonexistent)}).",
        f"- Isolated from tuning: {validation['isolated']}; unique IDs: {validation['unique_ids']}; not in Phase 6.2 IDs: {validation['not_in_phase62_ids']}.",
        f"- Passed: {validation['passed']}; failures: {len(failures)}.",
        "",
        "## Failures",
        "",
    ]
    if failures:
        for failure in failures:
            lines.append(f"- `{failure.get('id')}`: {failure['issue']} {failure.get('symbols', '')}".rstrip())
    else:
        lines.append("- None.")
    lines.extend([
        "",
        "The dataset is separate from `evaluation/dataset.py` and `evaluation/splits.json`; it is not used for Phase 6.2 or development tuning.",
        "Difficult questions were checked against existing paths/symbols in the frozen index; nonexistent questions were checked for an existing target path and an absent symbol.",
    ])
    (result_dir / "CHALLENGE_VALIDATION.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {dataset_path}")
    print(f"wrote {result_dir / 'challenge_validation.json'}")
    print(f"wrote {result_dir / 'CHALLENGE_VALIDATION.md'}")
    if failures:
        print(f"VALIDATION FAILED: {len(failures)} failures")
        return 1
    print("VALIDATION PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())