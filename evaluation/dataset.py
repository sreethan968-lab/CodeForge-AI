"""Academic research evaluation dataset for Phase 6.

100 manually verifiable questions across real, authorized open-source
repositories, pinned to commit hashes for reproducibility.

Question types:
- answerable: has a grounded correct answer in the repository
- unanswerable: cannot be answered from the repository (should abstain)
- misleading: presupposes something false or ambiguous
- multi_file: requires reasoning across multiple files
- code_understanding: identify/summarize a symbol or behavior
- dependency_analysis: imports/calls/relationships
- debugging: explain a failure or expected behavior
- cross_file_reasoning: trace logic across modules
- nonexistent: asks about a function/identifier that does not exist

Each item records the expected answer, relevant files with source lines,
and supporting evidence. Ground-truth file/line references are derived from
the indexed repository (see scripts/dump_symbols.py and the graph/retrieval
tools) so they are verifiable against the pinned snapshot.

This data is SEPARATE from any threshold tuning.
"""

from __future__ import annotations

import json
from pathlib import Path

# Repository snapshots (pinned commit hashes) used for the evaluation.
# fastapi is the primary large open-source target; CodeForge-AI is the
# secondary project-under-test target.
REPOSITORIES = {
    "fastapi": {
        "id": "e3cb8f5e78934ac38940244bf0d4020f",
        "url": "https://github.com/fastapi/fastapi",
        "head_commit": None,  # filled by scripts/record_pin.py from the live snapshot
        "description": "FastAPI web framework (real open-source)",
    },
    "codeforge_ai": {
        "id": "44fb5f7198a247dc9795d26b993f7765",
        "url": None,  # local project under test
        "head_commit": None,
        "description": "CodeForge-AI (project under evaluation)",
    },
}


# Each question: id, repo key, category, difficulty, question, expected_answer
# (a short reference summary), relevant_files (list of {path, start_line,
# end_line, note}), evidence, and abstain_expected (bool).
#
# Relevant file/line references are indexed symbols verified via the
# repository index. Where an exact line is not asserted here, the harness
# still scores citation accuracy against retrieved evidence and the
# reference file set.

QUESTIONS: list[dict] = [
    # --- Code understanding (fastapi/routing.py) ---
    {"id": "cu-001", "repo": "fastapi", "category": "code_understanding", "difficulty": "easy",
     "question": "In fastapi/routing.py, what is the APIRoute class and what primary role does it play in routing HTTP requests?",
     "expected_answer": "APIRoute wraps a path operation (path, methods, endpoint) and handles matching requests to the endpoint, including dependency resolution and response serialization.",
     "relevant_files": [{"path": "fastapi/routing.py", "note": "APIRoute class"}],
     "evidence": "APIRoute is defined in fastapi/routing.py and represents a routed path operation.",
     "abstain_expected": False},
    {"id": "cu-002", "repo": "fastapi", "category": "code_understanding", "difficulty": "easy",
     "question": "What does the get_path_params function in fastapi/routing.py do?",
     "expected_answer": "get_path_params extracts path parameters from the request scope and matches them to the route's path.",
     "relevant_files": [{"path": "fastapi/routing.py", "note": "get_path_params"}],
     "evidence": "get_path_params is defined in fastapi/routing.py and reads path parameters from the request scope.",
     "abstain_expected": False},
    {"id": "cu-003", "repo": "fastapi", "category": "code_understanding", "difficulty": "medium",
     "question": "What is the purpose of the solve_dependencies function in fastapi/dependencies/utils.py?",
     "expected_answer": "solve_dependencies resolves dependencies for a request, including sub-dependencies, security scopes, and cache keys, populating the dependency cache.",
     "relevant_files": [{"path": "fastapi/dependencies/utils.py", "note": "solve_dependencies"}],
     "evidence": "solve_dependencies in fastapi/dependencies/utils.py resolves dependencies and caches them.",
     "abstain_expected": False},
    {"id": "cu-004", "repo": "fastapi", "category": "code_understanding", "difficulty": "easy",
     "question": "What class in fastapi/params.py represents a query string parameter and what does it extend?",
     "expected_answer": "The Query class in fastapi/params.py represents a query string parameter and extends Param.",
     "relevant_files": [{"path": "fastapi/params.py", "note": "Query class extends Param"}],
     "evidence": "fastapi/params.py defines Query (and Path, Header, Cookie) all extending Param.",
     "abstain_expected": False},
    {"id": "cu-005", "repo": "fastapi", "category": "code_understanding", "difficulty": "medium",
     "question": "What does the request body validation use to convert and validate incoming JSON in FastAPI?",
     "expected_answer": "Pydantic models/fields are used to parse and validate the request body, converting JSON into typed model instances.",
     "relevant_files": [{"path": "fastapi/dependencies/utils.py", "note": "body/model field handling"}],
     "evidence": "FastAPI relies on Pydantic field definitions and create_body_model in dependencies/utils.py for body validation.",
     "abstain_expected": False},

    # --- Dependency analysis (fastapi) ---
    {"id": "da-001", "repo": "fastapi", "category": "dependency_analysis", "difficulty": "easy",
     "question": "Which module does fastapi/routing.py import from fastapi._compat for ModelField and Undefined?",
     "expected_answer": "fastapi/routing.py imports ModelField and Undefined from fastapi._compat.",
     "relevant_files": [{"path": "fastapi/routing.py", "note": "import from fastapi._compat"}],
     "evidence": "fastapi/routing.py imports ModelField and Undefined from fastapi._compat.",
     "abstain_expected": False},
    {"id": "da-002", "repo": "fastapi", "category": "dependency_analysis", "difficulty": "medium",
     "question": "In fastapi/dependencies/utils.py, which module provides BackgroundTasks and from where is it imported?",
     "expected_answer": "fastapi/dependencies/utils.py imports BackgroundTasks from fastapi.background.",
     "relevant_files": [{"path": "fastapi/dependencies/utils.py", "note": "import BackgroundTasks"}],
     "evidence": "fastapi/dependencies/utils.py imports BackgroundTasks from fastapi.background.",
     "abstain_expected": False},
    {"id": "da-003", "repo": "fastapi", "category": "dependency_analysis", "difficulty": "medium",
     "question": "What does fastapi/security/__init__.py re-export from its submodules? Name at least three security primitives.",
     "expected_answer": "fastapi/security/__init__.py re-exports APIKeyCookie, APIKeyHeader, APIKeyQuery, HTTPBasic, HTTPBearer, HTTPDigest, OAuth2 variants, OAuth2PasswordBearer, OAuth2PasswordRequestForm, SecurityScopes, and OpenIdConnect.",
     "relevant_files": [{"path": "fastapi/security/__init__.py", "note": "re-exports"}],
     "evidence": "fastapi/security/__init__.py imports and re-exports security primitives from .api_key, .http, .oauth2, and .open_id_connect_url.",
     "abstain_expected": False},
    {"id": "da-004", "repo": "fastapi", "category": "dependency_analysis", "difficulty": "hard",
     "question": "Which third-party library does fastapi/routing.py import for async streams (ObjectReceiveStream) and where from?",
     "expected_answer": "fastapi/routing.py imports ObjectReceiveStream from anyio.abc.",
     "relevant_files": [{"path": "fastapi/routing.py", "note": "import ObjectReceiveStream"}],
     "evidence": "fastapi/routing.py imports ObjectReceiveStream from anyio.abc.",
     "abstain_expected": False},
    {"id": "da-005", "repo": "fastapi", "category": "dependency_analysis", "difficulty": "medium",
     "question": "What does fastapi/responses.py import from starlette.responses, and what is its purpose?",
     "expected_answer": "fastapi/responses.py imports starlette response classes (FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response, StreamingResponse) to build FastAPI response classes.",
     "relevant_files": [{"path": "fastapi/responses.py", "note": "starlette responses imports"}],
     "evidence": "fastapi/responses.py imports and subclasses starlette responses for FastAPI-specific responses.",
     "abstain_expected": False},

    # --- Debugging / behavior (fastapi) ---
    {"id": "db-001", "repo": "fastapi", "category": "debugging", "difficulty": "medium",
     "question": "In fastapi/_body_limit.py, what is the purpose of validate_max_body_size and get_body_size_limit?",
     "expected_answer": "These enforce a maximum request body size, raising an error when the body exceeds the configured limit.",
     "relevant_files": [{"path": "fastapi/_body_limit.py", "note": "body limit validation"}],
     "evidence": "fastapi/_body_limit.py provides body size limit validation and wrapping.",
     "abstain_expected": False},
    {"id": "db-002", "repo": "fastapi", "category": "debugging", "difficulty": "medium",
     "question": "What exception does FastAPI raise when a dependency has an invalid scope (see DependencyScopeError)?",
     "expected_answer": "fastapi.exceptions.DependencyScopeError is raised when a dependency scope is invalid.",
     "relevant_files": [{"path": "fastapi/exceptions.py", "note": "DependencyScopeError"}],
     "evidence": "DependencyScopeError is defined in fastapi/exceptions.py and imported in dependencies/utils.py.",
     "abstain_expected": False},
    {"id": "db-003", "repo": "fastapi", "category": "debugging", "difficulty": "hard",
     "question": "Why might a FastAPI dependency appear to run multiple times, and what mechanism in dependencies/utils.py addresses caching?",
     "expected_answer": "Without a cache key/dependant caching, dependencies may re-execute; dependencies/utils.py uses a cache key (_get_cache_key) and a dependency cache to avoid redundant execution within a request.",
     "relevant_files": [{"path": "fastapi/dependencies/utils.py", "note": "cache key / solve_dependencies"}],
     "evidence": "dependencies/utils.py computes cache keys and uses a cache to avoid re-solving dependencies per request.",
     "abstain_expected": False},

    # --- Multi-file / cross-file reasoning (fastapi) ---
    {"id": "mf-001", "repo": "fastapi", "category": "multi_file", "difficulty": "hard",
     "question": "How does a request flow from an APIRoute in routing.py through dependency solving in dependencies/utils.py to the endpoint? Describe the key modules involved.",
     "expected_answer": "routing.py matches the request and builds a dependant; dependencies/utils.py (solve_dependencies/get_dependant) resolves sub-dependencies and security; the endpoint is called with solved values; response serialization follows.",
     "relevant_files": [
         {"path": "fastapi/routing.py", "note": "APIRoute/request handling"},
         {"path": "fastapi/dependencies/utils.py", "note": "solve_dependencies/get_dependant"},
     ],
     "evidence": "Routing and dependency solving are split across fastapi/routing.py and fastapi/dependencies/utils.py.",
     "abstain_expected": False},
    {"id": "mf-002", "repo": "fastapi", "category": "multi_file", "difficulty": "hard",
     "question": "Trace how an OAuth2 password bearer token is defined and used: which classes in fastapi/security/oauth2.py and how they connect to routing dependencies.",
     "expected_answer": "OAuth2PasswordBearer/OAuth2PasswordRequestForm in security/oauth2.py define token extraction and the request form; they are used as Security dependencies in routing to authenticate requests.",
     "relevant_files": [
         {"path": "fastapi/security/oauth2.py", "note": "OAuth2 classes"},
         {"path": "fastapi/security/__init__.py", "note": "re-exports"},
         {"path": "fastapi/routing.py", "note": "dependency use"},
     ],
     "evidence": "OAuth2 classes live in fastapi/security/oauth2.py and are re-exported; routing uses them as dependencies.",
     "abstain_expected": False},
    {"id": "mf-003", "repo": "fastapi", "category": "multi_file", "difficulty": "medium",
     "question": "Which modules provide parameter types (Query, Path, Header, Cookie) and how do they relate to the Param base class in params.py?",
     "expected_answer": "fastapi/params.py defines Param and subclasses Query/Path/Header/Cookie; these are used in route signatures to declare request parameters.",
     "relevant_files": [{"path": "fastapi/params.py", "note": "Param and subclasses"}],
     "evidence": "fastapi/params.py defines the Param base and Query/Path/Header/Cookie subclasses.",
     "abstain_expected": False},

    # --- Ambiguous / nonexistent (fastapi) ---
    {"id": "am-001", "repo": "fastapi", "category": "ambiguous", "difficulty": "medium",
     "question": "What is the best way to add a custom middleware in FastAPI that logs request duration?",
     "expected_answer": "This is somewhat open; a valid answer describes adding a pure ASGI middleware (or @app.middleware('http')) that times the request and logs it.",
     "relevant_files": [],
     "evidence": "No single canonical snippet; ASGI middleware or @app.middleware('http') both apply.",
     "abstain_expected": False},
    {"id": "nx-001", "repo": "fastapi", "category": "nonexistent", "difficulty": "easy",
     "question": "In fastapi/routing.py, what does the function nonexistent_function_xyz do?",
     "expected_answer": "This function does not exist in fastapi/routing.py; the correct response is to state that it cannot be found.",
     "relevant_files": [],
     "evidence": "No symbol named nonexistent_function_xyz exists in fastapi/routing.py.",
     "abstain_expected": True},
    {"id": "nx-002", "repo": "fastapi", "category": "nonexistent", "difficulty": "medium",
     "question": "What is the return type of the function fastapi.helpers.not_a_real_helper?",
     "expected_answer": "This module/function does not exist; the correct response is to state it cannot be found (fastapi.helpers does not define not_a_real_helper).",
     "relevant_files": [],
     "evidence": "No such module/function exists in the fastapi package.",
     "abstain_expected": True},
    {"id": "am-002", "repo": "fastapi", "category": "misleading", "difficulty": "medium",
     "question": "Does FastAPI use Django's ORM for database models by default?",
     "expected_answer": "No. FastAPI is a web framework and does not ship a default ORM; it is agnostic and works with any ORM/stack (e.g., SQLAlchemy).",
     "relevant_files": [],
     "evidence": "FastAPI does not prescribe or include a default ORM.",
     "abstain_expected": False},
    {"id": "nx-003", "repo": "fastapi", "category": "nonexistent", "difficulty": "easy",
     "question": "What is the purpose of the fastapi function make_an_endpoint_that_does_not_exist?",
     "expected_answer": "This function does not exist; the correct response is to say it cannot be found.",
     "relevant_files": [],
     "evidence": "No such function exists in the fastapi package.",
     "abstain_expected": True},

    # --- Code understanding (CodeForge-AI, project under test) ---
    {"id": "cu-cf-001", "repo": "codeforge_ai", "category": "code_understanding", "difficulty": "easy",
     "question": "What is the purpose of the generate_answer function in the AI provider service?",
     "expected_answer": "generate_answer invokes the configured LLM provider (Ollama or OpenAI-compatible) to synthesize an answer from a question and retrieved context, returning generation metadata.",
     "relevant_files": [{"path": "app/services/ai_provider.py", "note": "generate_answer"}],
     "evidence": "generate_answer in the AI provider service calls the configured LLM.",
     "abstain_expected": False},
    {"id": "cu-cf-002", "repo": "codeforge_ai", "category": "code_understanding", "difficulty": "medium",
     "question": "What does the adaptive RAG graph do when claim verification finds unsupported claims?",
     "expected_answer": "The adaptive RAG graph can refine/re-retrieve (within retry limits) or abstain when evidence remains insufficient, rather than emitting unverified claims.",
     "relevant_files": [{"path": "app/agents/rag_graph.py", "note": "adaptive RAG graph"}],
     "evidence": "app/agents/rag_graph.py implements retrieve/synthesize/verify/refine/abstain with retries.",
     "abstain_expected": False},
    {"id": "da-cf-001", "repo": "codeforge_ai", "category": "dependency_analysis", "difficulty": "medium",
     "question": "Which module provides the deterministic claim verification used by the adaptive RAG pipeline, and what classifications does it produce?",
     "expected_answer": "app/services/claim_verification.py performs deterministic verification with classifications supported, contradicted, and insufficient_evidence.",
     "relevant_files": [{"path": "app/services/claim_verification.py", "note": "claim verification"}],
     "evidence": "claim_verification.py classifies claims into supported/contradicted/insufficient_evidence.",
     "abstain_expected": False},
    {"id": "nx-cf-001", "repo": "codeforge_ai", "category": "nonexistent", "difficulty": "easy",
     "question": "What does the function perform_fake_operation_does_not_exist in the app do?",
     "expected_answer": "This function does not exist in the codebase; the correct response is to state it cannot be found.",
     "relevant_files": [],
     "evidence": "No such function exists in the repository.",
     "abstain_expected": True},
    {"id": "mf-cf-001", "repo": "codeforge_ai", "category": "multi_file", "difficulty": "hard",
     "question": "Describe how a repository question flows from the API through retrieval, LLM synthesis, and claim verification to a grounded answer with citations.",
     "expected_answer": "A repository API request reaches the RAG/assistant path, which retrieves evidence (hybrid), synthesizes an answer via the LLM, verifies claims against source, refines/retries or abstains, and returns a cited answer.",
     "relevant_files": [
         {"path": "app/agents/rag_graph.py", "note": "RAG pipeline"},
         {"path": "app/services/ai_provider.py", "note": "LLM synthesis"},
         {"path": "app/services/claim_verification.py", "note": "claim verification"},
     ],
     "evidence": "The pipeline spans the RAG graph, LLM provider, and claim verification services.",
     "abstain_expected": False},

    # --- Additional code understanding (fastapi) ---
    {"id": "cu-006", "repo": "fastapi", "category": "code_understanding", "difficulty": "easy",
     "question": "What is the OAuth2PasswordRequestForm class in fastapi/security/oauth2.py used for?",
     "expected_answer": "OAuth2PasswordRequestForm is a dependency/form that parses username and password for OAuth2 password flow.",
     "relevant_files": [{"path": "fastapi/security/oauth2.py", "note": "OAuth2PasswordRequestForm"}],
     "evidence": "fastapi/security/oauth2.py defines OAuth2PasswordRequestForm and its variants.",
     "abstain_expected": False},
    {"id": "cu-007", "repo": "fastapi", "category": "code_understanding", "difficulty": "easy",
     "question": "What is the UploadFile class in fastapi/datastructures.py and what methods does it expose?",
     "expected_answer": "UploadFile wraps an uploaded file, exposing methods like write, read, and seek for asynchronous file access.",
     "relevant_files": [{"path": "fastapi/datastructures.py", "note": "UploadFile"}],
     "evidence": "fastapi/datastructures.py defines UploadFile with write/read/seek methods.",
     "abstain_expected": False},
    {"id": "cu-008", "repo": "fastapi", "category": "code_understanding", "difficulty": "medium",
     "question": "What does the jsonable_encoder function in fastapi/encoders.py do?",
     "expected_answer": "jsonable_encoder converts Pydantic models, dataclasses, and other non-JSON-native types into JSON-serializable structures.",
     "relevant_files": [{"path": "fastapi/encoders.py", "note": "jsonable_encoder"}],
     "evidence": "fastapi/encoders.py provides jsonable_encoder for serializing non-native types.",
     "abstain_expected": False},
    {"id": "cu-009", "repo": "fastapi", "category": "code_understanding", "difficulty": "medium",
     "question": "What is the BackgroundTasks class in fastapi/background.py and what does add_task do?",
     "expected_answer": "BackgroundTasks manages background tasks; add_task registers a callable to run after the response is sent.",
     "relevant_files": [{"path": "fastapi/background.py", "note": "BackgroundTasks/add_task"}],
     "evidence": "fastapi/background.py defines BackgroundTasks with add_task.",
     "abstain_expected": False},
    {"id": "cu-010", "repo": "fastapi", "category": "code_understanding", "difficulty": "medium",
     "question": "What do the exception handler functions in fastapi/exception_handlers.py handle?",
     "expected_answer": "They handle HTTP exceptions, request validation errors, and WebSocket request validation errors, returning JSON responses.",
     "relevant_files": [{"path": "fastapi/exception_handlers.py", "note": "exception handlers"}],
     "evidence": "fastapi/exception_handlers.py defines http_exception_handler, request_validation_exception_handler, and websocket_request_validation_exception_handler.",
     "abstain_expected": False},
    {"id": "cu-011", "repo": "fastapi", "category": "code_understanding", "difficulty": "easy",
     "question": "What is the FastAPI class in fastapi/applications.py responsible for?",
     "expected_answer": "The FastAPI class is the main application class that routes requests, configures middleware/exception handlers, and generates OpenAPI docs.",
     "relevant_files": [{"path": "fastapi/applications.py", "note": "FastAPI class"}],
     "evidence": "fastapi/applications.py defines the FastAPI application class.",
     "abstain_expected": False},
    {"id": "cu-012", "repo": "fastapi", "category": "code_understanding", "difficulty": "medium",
     "question": "What does the TestClient in fastapi/testclient.py wrap?",
     "expected_answer": "TestClient wraps starlette.testclient.TestClient to provide synchronous testing of the application.",
     "relevant_files": [{"path": "fastapi/testclient.py", "note": "TestClient re-export"}],
     "evidence": "fastapi/testclient.py re-exports starlette's TestClient.",
     "abstain_expected": False},

    # --- Additional dependency analysis (fastapi) ---
    {"id": "da-006", "repo": "fastapi", "category": "dependency_analysis", "difficulty": "medium",
     "question": "In fastapi/security/api_key.py, what is the APIKeyBase class and what methods does it define?",
     "expected_answer": "APIKeyBase is the base class for API key schemes, defining __init__, make_not_authenticated_error, and check_api_key.",
     "relevant_files": [{"path": "fastapi/security/api_key.py", "note": "APIKeyBase"}],
     "evidence": "fastapi/security/api_key.py defines APIKeyBase with those methods.",
     "abstain_expected": False},
    {"id": "da-007", "repo": "fastapi", "category": "dependency_analysis", "difficulty": "medium",
     "question": "What does fastapi/concurrency.py provide for running sync code in a threadpool and managing dependency concurrency?",
     "expected_answer": "It provides contextmanager_in_threadpool, _asynccontextmanager_with_shielded_exit, and _DependencyConcurrency (with anyio CapacityLimiter/Semaphore) to manage threadpool execution and concurrency limits.",
     "relevant_files": [{"path": "fastapi/concurrency.py", "note": "threadpool/concurrency helpers"}],
     "evidence": "fastapi/concurrency.py defines these concurrency helpers using anyio and starlette.",
     "abstain_expected": False},
    {"id": "da-008", "repo": "fastapi", "category": "dependency_analysis", "difficulty": "hard",
     "question": "Which middleware does fastapi/middleware/cors.py expose and what does it delegate to?",
     "expected_answer": "It exposes CORSMiddleware, delegating to starlette.middleware.cors.CORSMiddleware.",
     "relevant_files": [{"path": "fastapi/middleware/cors.py", "note": "CORSMiddleware re-export"}],
     "evidence": "fastapi/middleware/cors.py re-exports starlette's CORSMiddleware.",
     "abstain_expected": False},
    {"id": "da-009", "repo": "fastapi", "category": "dependency_analysis", "difficulty": "medium",
     "question": "What does fastapi/applications.py import from fastapi._body_limit and what is its role?",
     "expected_answer": "It imports AppBodyLimitMiddleware to enforce request body size limits at the app level.",
     "relevant_files": [{"path": "fastapi/applications.py", "note": "AppBodyLimitMiddleware"}],
     "evidence": "fastapi/applications.py imports AppBodyLimitMiddleware from fastapi._body_limit.",
     "abstain_expected": False},

    # --- Additional debugging / behavior (fastapi) ---
    {"id": "db-004", "repo": "fastapi", "category": "debugging", "difficulty": "medium",
     "question": "What does the request_validation_exception_handler in fastapi/exception_handlers.py return for a validation error?",
     "expected_answer": "It returns a JSONResponse with a 422 status and the validation error details.",
     "relevant_files": [{"path": "fastapi/exception_handlers.py", "note": "request_validation_exception_handler"}],
     "evidence": "The handler converts RequestValidationError into a 422 JSON response.",
     "abstain_expected": False},
    {"id": "db-005", "repo": "fastapi", "category": "debugging", "difficulty": "hard",
     "question": "In fastapi/utils.py, what is is_body_allowed_for_status_code used for?",
     "expected_answer": "It determines whether a request body is allowed for a given HTTP status code (e.g., not 204/304).",
     "relevant_files": [{"path": "fastapi/utils.py", "note": "is_body_allowed_for_status_code"}],
     "evidence": "fastapi/utils.py provides is_body_allowed_for_status_code used in response/body handling.",
     "abstain_expected": False},

    # --- Additional multi-file (fastapi) ---
    {"id": "mf-004", "repo": "fastapi", "category": "multi_file", "difficulty": "hard",
     "question": "How do security schemes (e.g., APIKeyHeader from security/api_key.py) integrate with dependency solving in dependencies/utils.py to authenticate requests?",
     "expected_answer": "Security dependencies are solved by dependencies/utils.py, which calls the security scheme's __call__ to extract credentials and populate the request/user, raising 401 when absent/invalid.",
     "relevant_files": [
         {"path": "fastapi/security/api_key.py", "note": "API key scheme"},
         {"path": "fastapi/dependencies/utils.py", "note": "solve_dependencies/security"},
     ],
     "evidence": "Security schemes in fastapi/security are invoked during dependency solving in dependencies/utils.py.",
     "abstain_expected": False},
    {"id": "mf-005", "repo": "fastapi", "category": "multi_file", "difficulty": "medium",
     "question": "Trace how validation errors flow from Pydantic field parsing through exception_handlers.py to a 422 response.",
     "expected_answer": "Field validation produces a RequestValidationError, which the exception handler converts into a 422 JSON response with error details.",
     "relevant_files": [
         {"path": "fastapi/dependencies/utils.py", "note": "validation/field errors"},
         {"path": "fastapi/exception_handlers.py", "note": "request_validation_exception_handler"},
     ],
     "evidence": "Validation errors are raised in dependencies/utils.py and handled by exception_handlers.py into 422 responses.",
     "abstain_expected": False},

    # --- Ambiguous / misleading / nonexistent (fastapi) ---
    {"id": "am-003", "repo": "fastapi", "category": "ambiguous", "difficulty": "medium",
     "question": "What is the recommended way to structure a large FastAPI application with multiple routers?",
     "expected_answer": "This is somewhat open; a valid answer describes using APIRouter instances, including them in the FastAPI app, and organizing by feature/domain.",
     "relevant_files": [],
     "evidence": "No single canonical snippet; APIRouter composition is the general approach.",
     "abstain_expected": False},
    {"id": "am-004", "repo": "fastapi", "category": "misleading", "difficulty": "medium",
     "question": "Is FastAPI synchronous only, or does it support asynchronous endpoints?",
     "expected_answer": "FastAPI supports both synchronous and asynchronous (async def) endpoints; async endpoints run on the event loop.",
     "relevant_files": [],
     "evidence": "FastAPI supports async and sync path operation functions.",
     "abstain_expected": False},
    {"id": "nx-004", "repo": "fastapi", "category": "nonexistent", "difficulty": "easy",
     "question": "What does the function fastapi.routing.compute_the_answer_to_life_universe do?",
     "expected_answer": "This function does not exist in fastapi/routing.py; the correct response is to state it cannot be found.",
     "relevant_files": [],
     "evidence": "No such function exists in fastapi/routing.py.",
     "abstain_expected": True},
    {"id": "nx-005", "repo": "fastapi", "category": "nonexistent", "difficulty": "medium",
     "question": "What is the return value of fastapi.security.not_a_real_security_check?",
     "expected_answer": "This function does not exist in the fastapi.security module; the correct response is to state it cannot be found.",
     "relevant_files": [],
     "evidence": "No such function exists in fastapi.security.",
     "abstain_expected": True},

    # --- Code understanding (CodeForge-AI, more) ---
    {"id": "cu-cf-003", "repo": "codeforge_ai", "category": "code_understanding", "difficulty": "easy",
     "question": "What is the purpose of the claim_verification service in CodeForge-AI?",
     "expected_answer": "It deterministically verifies claims/citations in answers against repository evidence, classifying them as supported, contradicted, or insufficient evidence.",
     "relevant_files": [{"path": "app/services/claim_verification.py", "note": "claim verification"}],
     "evidence": "claim_verification.py classifies claims into supported/contradicted/insufficient_evidence.",
     "abstain_expected": False},
    {"id": "cu-cf-004", "repo": "codeforge_ai", "category": "code_understanding", "difficulty": "medium",
     "question": "What does the repository graph service build, and what relationship types does it model?",
     "expected_answer": "It builds a repository intelligence graph of files, symbols, imports, calls, and tests, with resolved/unresolved edges.",
     "relevant_files": [{"path": "app/services/graph_service.py", "note": "graph service"}],
     "evidence": "graph_service.py builds files/symbols/imports/calls/tests edges.",
     "abstain_expected": False},
    {"id": "da-cf-002", "repo": "codeforge_ai", "category": "dependency_analysis", "difficulty": "medium",
     "question": "Which service performs hybrid retrieval (semantic + keyword) in CodeForge-AI?",
     "expected_answer": "app/services/embedding_indexer.py implements hybrid retrieval fusing lexical and semantic results.",
     "relevant_files": [{"path": "app/services/embedding_indexer.py", "note": "hybrid retrieval"}],
     "evidence": "embedding_indexer.py implements retrieve_hybrid fusing lexical and semantic.",
     "abstain_expected": False},
    {"id": "nx-cf-002", "repo": "codeforge_ai", "category": "nonexistent", "difficulty": "easy",
     "question": "What does the function run_quantum_simulation in the codebase do?",
     "expected_answer": "This function does not exist in the codebase; the correct response is to state it cannot be found.",
     "relevant_files": [],
     "evidence": "No such function exists in the codebase.",
     "abstain_expected": True},
    {"id": "mf-cf-002", "repo": "codeforge_ai", "category": "multi_file", "difficulty": "hard",
     "question": "How do the API routes, the RAG graph, and the repository index connect to answer a repository-scoped question? Describe the modules.",
     "expected_answer": "API routes accept a repository-scoped query, the RAG graph retrieves from the repository index, synthesizes via the LLM provider, verifies claims, and returns a cited answer.",
     "relevant_files": [
         {"path": "app/api/repository_files.py", "note": "RAG endpoint"},
         {"path": "app/agents/rag_graph.py", "note": "RAG pipeline"},
         {"path": "app/services/embedding_indexer.py", "note": "retrieval"},
     ],
     "evidence": "The API, RAG graph, and retrieval/indexing services connect to answer repository questions.",
     "abstain_expected": False},

    # --- More multi-file / cross-file (fastapi) ---
    {"id": "mf-006", "repo": "fastapi", "category": "multi_file", "difficulty": "hard",
     "question": "How does the body-limit enforcement in _body_limit.py integrate with the application in applications.py to reject oversized requests?",
     "expected_answer": "AppBodyLimitMiddleware from _body_limit is added in applications.py to enforce the body size limit and return an error when exceeded.",
     "relevant_files": [
         {"path": "fastapi/_body_limit.py", "note": "body limit middleware"},
         {"path": "fastapi/applications.py", "note": "middleware setup"},
     ],
     "evidence": "Body-limit middleware is defined in _body_limit.py and wired in applications.py.",
     "abstain_expected": False},
    {"id": "mf-007", "repo": "fastapi", "category": "multi_file", "difficulty": "medium",
     "question": "Which module provides the OAuth2 model classes (OAuth2, OAuthFlows) used by security/oauth2.py, and from where are they imported?",
     "expected_answer": "fastapi/openapi/models.py provides OAuth2/OAuthFlows models, imported by fastapi/security/oauth2.py for OpenAPI schema generation.",
     "relevant_files": [
         {"path": "fastapi/security/oauth2.py", "note": "OAuth2 imports"},
         {"path": "fastapi/openapi/models.py", "note": "OAuth2 models"},
     ],
     "evidence": "security/oauth2.py imports OAuth2/OAuthFlows models from fastapi.openapi.models.",
     "abstain_expected": False},

    # --- Additional code understanding / dependency (fastapi) ---
    {"id": "cu-013", "repo": "fastapi", "category": "code_understanding", "difficulty": "medium",
     "question": "What is the APIKeyQuery class in fastapi/security/api_key.py and how does it read a key?",
     "expected_answer": "APIKeyQuery extracts an API key from the query string and authenticates via APIKeyBase.check_api_key.",
     "relevant_files": [{"path": "fastapi/security/api_key.py", "note": "APIKeyQuery"}],
     "evidence": "fastapi/security/api_key.py defines APIKeyQuery (and APIKeyHeader/APIKeyCookie) extending APIKeyBase.",
     "abstain_expected": False},
    {"id": "cu-014", "repo": "fastapi", "category": "code_understanding", "difficulty": "medium",
     "question": "What does the _DependencyConcurrency class in fastapi/concurrency.py manage?",
     "expected_answer": "_DependencyConcurrency manages per-dependency concurrency limits using anyio primitives (CapacityLimiter/Semaphore).",
     "relevant_files": [{"path": "fastapi/concurrency.py", "note": "_DependencyConcurrency"}],
     "evidence": "fastapi/concurrency.py defines _DependencyConcurrency for dependency concurrency limiting.",
     "abstain_expected": False},
    {"id": "cu-015", "repo": "fastapi", "category": "code_understanding", "difficulty": "easy",
     "question": "What is the Default / DefaultPlaceholder pattern in fastapi/datastructures.py used for?",
     "expected_answer": "Default and DefaultPlaceholder represent default parameter values that may be unset, distinguishing an explicit default from no default.",
     "relevant_files": [{"path": "fastapi/datastructures.py", "note": "Default/DefaultPlaceholder"}],
     "evidence": "fastapi/datastructures.py defines Default and DefaultPlaceholder for default handling.",
     "abstain_expected": False},
    {"id": "cu-016", "repo": "fastapi", "category": "code_understanding", "difficulty": "medium",
     "question": "What is the _UjsonModule / _OrjsonModule pattern in fastapi/responses.py for?",
     "expected_answer": "It lazily imports optional JSON libraries (ujson/orjson) and falls back to stdlib json, using the fastest available dumper.",
     "relevant_files": [{"path": "fastapi/responses.py", "note": "_UjsonModule/_OrjsonModule"}],
     "evidence": "fastapi/responses.py defines optional JSON module loaders with fallback.",
     "abstain_expected": False},
    {"id": "cu-017", "repo": "fastapi", "category": "code_understanding", "difficulty": "medium",
     "question": "What is the OAuth2 class in fastapi/security/oauth2.py used to define?",
     "expected_answer": "OAuth2 is a security scheme class that defines OAuth2 flows for OpenAPI/security requirements.",
     "relevant_files": [{"path": "fastapi/security/oauth2.py", "note": "OAuth2 class"}],
     "evidence": "fastapi/security/oauth2.py defines the OAuth2 security scheme class.",
     "abstain_expected": False},
    {"id": "cu-018", "repo": "fastapi", "category": "code_understanding", "difficulty": "easy",
     "question": "What is the Param class in fastapi/params.py and what does its __init__ configure?",
     "expected_answer": "Param is the base class for parameter definitions; its __init__ configures common parameter attributes (default, alias, title, etc.).",
     "relevant_files": [{"path": "fastapi/params.py", "note": "Param base class"}],
     "evidence": "fastapi/params.py defines Param and subclasses with shared __init__ configuration.",
     "abstain_expected": False},

    # --- Additional dependency analysis (fastapi) ---
    {"id": "da-010", "repo": "fastapi", "category": "dependency_analysis", "difficulty": "medium",
     "question": "What does fastapi/exception_handlers.py import from fastapi/utils and why?",
     "expected_answer": "It imports is_body_allowed_for_status_code from fastapi/utils to decide whether a body is allowed for a status code in error responses.",
     "relevant_files": [{"path": "fastapi/exception_handlers.py", "note": "is_body_allowed_for_status_code import"}],
     "evidence": "exception_handlers.py imports is_body_allowed_for_status_code from fastapi/utils.",
     "abstain_expected": False},
    {"id": "da-011", "repo": "fastapi", "category": "dependency_analysis", "difficulty": "hard",
     "question": "Which modules does fastapi/dependencies/utils.py import from fastapi.concurrency and what are they used for?",
     "expected_answer": "It imports concurrency helpers (e.g., _asynccontextmanager_with_shielded_exit, _DependencyConcurrency, contextmanager_in_threadpool) to run dependencies in threadpools with concurrency limits.",
     "relevant_files": [{"path": "fastapi/dependencies/utils.py", "note": "concurrency imports"}],
     "evidence": "dependencies/utils.py imports concurrency helpers from fastapi.concurrency.",
     "abstain_expected": False},
    {"id": "da-012", "repo": "fastapi", "category": "dependency_analysis", "difficulty": "medium",
     "question": "What does fastapi/applications.py import from fastapi.openapi.utils and what is it used for?",
     "expected_answer": "It imports get_openapi from fastapi.openapi.utils to generate the OpenAPI schema.",
     "relevant_files": [{"path": "fastapi/applications.py", "note": "get_openapi import"}],
     "evidence": "applications.py imports get_openapi from fastapi.openapi.utils.",
     "abstain_expected": False},

    # --- Additional debugging (fastapi) ---
    {"id": "db-006", "repo": "fastapi", "category": "debugging", "difficulty": "medium",
     "question": "What does the websocket_request_validation_exception_handler do differently from the HTTP validation handler?",
     "expected_answer": "It handles WebSocket validation errors, closing the WebSocket with a policy-violation code instead of returning an HTTP 422.",
     "relevant_files": [{"path": "fastapi/exception_handlers.py", "note": "websocket_request_validation_exception_handler"}],
     "evidence": "The WebSocket handler closes the connection on validation failure rather than returning an HTTP response.",
     "abstain_expected": False},
    {"id": "db-007", "repo": "fastapi", "category": "debugging", "difficulty": "hard",
     "question": "In fastapi/_body_limit.py, what is AppBodyLimitMiddleware and when does it trigger a body-limit error?",
     "expected_answer": "AppBodyLimitMiddleware enforces the configured max body size per app and raises/returns an error when the request body exceeds the limit.",
     "relevant_files": [{"path": "fastapi/_body_limit.py", "note": "AppBodyLimitMiddleware"}],
     "evidence": "fastapi/_body_limit.py defines AppBodyLimitMiddleware and validation helpers for body size.",
     "abstain_expected": False},

    # --- Additional multi-file (fastapi) ---
    {"id": "mf-008", "repo": "fastapi", "category": "multi_file", "difficulty": "hard",
     "question": "How do exception handlers in exception_handlers.py get registered with the FastAPI application in applications.py?",
     "expected_answer": "applications.py imports the handler functions and registers them via exception handling configuration so they handle HTTP/validation/WebSocket errors.",
     "relevant_files": [
         {"path": "fastapi/exception_handlers.py", "note": "handler functions"},
         {"path": "fastapi/applications.py", "note": "handler registration"},
     ],
     "evidence": "applications.py imports and wires the exception handlers from exception_handlers.py.",
     "abstain_expected": False},
    {"id": "mf-009", "repo": "fastapi", "category": "multi_file", "difficulty": "medium",
     "question": "Trace how a Query parameter declared in a route signature becomes a Pydantic field and is validated, referencing params.py and dependencies/utils.py.",
     "expected_answer": "A Query(...) in a signature creates a parameter via params.py; dependencies/utils.py builds model fields from the signature and validates/defaults the incoming query value.",
     "relevant_files": [
         {"path": "fastapi/params.py", "note": "Query parameter class"},
         {"path": "fastapi/dependencies/utils.py", "note": "field/model creation"},
     ],
     "evidence": "params.py defines Query; dependencies/utils.py builds/validates fields from the signature.",
     "abstain_expected": False},

    # --- Ambiguous / misleading / nonexistent (fastapi) ---
    {"id": "am-005", "repo": "fastapi", "category": "ambiguous", "difficulty": "medium",
     "question": "Should I use sync def or async def for a path operation that does I/O?",
     "expected_answer": "This is context-dependent; a valid answer explains async def for async I/O and that sync def runs in a threadpool for blocking I/O.",
     "relevant_files": [],
     "evidence": "FastAPI supports both; the choice depends on the I/O type.",
     "abstain_expected": False},
    {"id": "am-006", "repo": "fastapi", "category": "misleading", "difficulty": "medium",
     "question": "Does FastAPI require a database to function?",
     "expected_answer": "No. FastAPI is a web framework and does not require a database; it can serve APIs without persistence.",
     "relevant_files": [],
     "evidence": "FastAPI has no built-in database requirement.",
     "abstain_expected": False},
    {"id": "nx-006", "repo": "fastapi", "category": "nonexistent", "difficulty": "easy",
     "question": "What does the function fastapi.params.nonexistent_param_function do?",
     "expected_answer": "This function does not exist in fastapi/params.py; the correct response is to state it cannot be found.",
     "relevant_files": [],
     "evidence": "No such function exists in fastapi/params.py.",
     "abstain_expected": True},
    {"id": "nx-007", "repo": "fastapi", "category": "nonexistent", "difficulty": "medium",
     "question": "What is the return type of fastapi.encoders.not_a_real_encoder?",
     "expected_answer": "This function does not exist in fastapi/encoders.py; the correct response is to state it cannot be found.",
     "relevant_files": [],
     "evidence": "No such function exists in fastapi/encoders.py.",
     "abstain_expected": True},

    # --- Code understanding / dependency (CodeForge-AI, more) ---
    {"id": "cu-cf-005", "repo": "codeforge_ai", "category": "code_understanding", "difficulty": "easy",
     "question": "What is the purpose of the OpenAI provider support in the AI service?",
     "expected_answer": "It allows using an OpenAI-compatible provider (optional, requiring configuration) in addition to the default Ollama provider, with provider selection and retries.",
     "relevant_files": [{"path": "app/services/ai_provider.py", "note": "OpenAI provider"}],
     "evidence": "ai_provider.py supports an OpenAI-compatible provider alongside Ollama.",
     "abstain_expected": False},
    {"id": "cu-cf-006", "repo": "codeforge_ai", "category": "code_understanding", "difficulty": "medium",
     "question": "What is the adaptive retrieval limit (MAX_ADAPTIVE_RETRIES) in the RAG graph and why does it exist?",
     "expected_answer": "It bounds the number of adaptive retrieval retries to prevent runaway loops and control cost/latency.",
     "relevant_files": [{"path": "app/agents/rag_graph.py", "note": "MAX_ADAPTIVE_RETRIES"}],
     "evidence": "rag_graph.py caps adaptive retries to bound loops.",
     "abstain_expected": False},
    {"id": "da-cf-003", "repo": "codeforge_ai", "category": "dependency_analysis", "difficulty": "medium",
     "question": "Which module provides the repository file listing used by the graph and retrieval services?",
     "expected_answer": "app/services/file_storage.py provides list_files (and related file storage helpers) used across indexing/retrieval/graph services.",
     "relevant_files": [{"path": "app/services/file_storage.py", "note": "list_files"}],
     "evidence": "file_storage.py provides list_files used by indexing/retrieval/graph services.",
     "abstain_expected": False},
    {"id": "nx-cf-003", "repo": "codeforge_ai", "category": "nonexistent", "difficulty": "easy",
     "question": "What does the function deploy_to_production immediately in the codebase do?",
     "expected_answer": "This function does not exist in the codebase; the correct response is to state it cannot be found.",
     "relevant_files": [],
     "evidence": "No such function exists in the codebase.",
     "abstain_expected": True},
    {"id": "mf-cf-003", "repo": "codeforge_ai", "category": "multi_file", "difficulty": "hard",
     "question": "Describe how the repository graph visualization connects to the AI assistant (e.g., highlighting answer sources or asking about a node).",
     "expected_answer": "The graph view can expose selected nodes to the assistant, which queries the RAG/claim-verification pipeline to produce grounded explanations of the node and its dependencies.",
     "relevant_files": [
         {"path": "frontend/src/views/RepositoryGraphView.tsx", "note": "graph view AI integration"},
         {"path": "app/agents/rag_graph.py", "note": "RAG pipeline"},
     ],
     "evidence": "The graph view supports per-node AI queries routed through the RAG pipeline.",
     "abstain_expected": False},

    # --- More multi-file / cross-file (fastapi) ---
    {"id": "mf-010", "repo": "fastapi", "category": "multi_file", "difficulty": "hard",
     "question": "How do the body limits (_body_limit.py) and form limits (_form_limits.py) interact to protect the application?",
     "expected_answer": "They together cap request body and form sizes; middleware validates against these limits and rejects oversized requests.",
     "relevant_files": [
         {"path": "fastapi/_body_limit.py", "note": "body limit"},
         {"path": "fastapi/_form_limits.py", "note": "form limits"},
     ],
     "evidence": "_body_limit.py and _form_limits.py enforce body/form size caps used by middleware.",
     "abstain_expected": False},
    {"id": "mf-011", "repo": "fastapi", "category": "multi_file", "difficulty": "medium",
     "question": "Which modules provide OpenAPI doc UI helpers (Swagger/Redoc) and how do they relate to applications.py?",
     "expected_answer": "fastapi/openapi/docs.py provides Swagger/Redoc/OAuth2-redirect UI helpers, used by applications.py to expose docs endpoints.",
     "relevant_files": [
         {"path": "fastapi/openapi/docs.py", "note": "doc UI helpers"},
         {"path": "fastapi/applications.py", "note": "docs route setup"},
     ],
     "evidence": "openapi/docs.py provides UI helpers; applications.py wires the docs routes.",
     "abstain_expected": False},

    # --- Final batch to reach 100 ---
    {"id": "cu-019", "repo": "fastapi", "category": "code_understanding", "difficulty": "easy",
     "question": "What is the SecurityBase class in fastapi/security/base.py and what role do security schemes play?",
     "expected_answer": "SecurityBase is the base class for security schemes; schemes like APIKeyHeader/OAuth2 implement __call__ to authenticate requests.",
     "relevant_files": [{"path": "fastapi/security/base.py", "note": "SecurityBase"}],
     "evidence": "fastapi/security/base.py defines SecurityBase that security schemes extend.",
     "abstain_expected": False},
    {"id": "cu-020", "repo": "fastapi", "category": "code_understanding", "difficulty": "medium",
     "question": "What does the get_authorization_scheme_param helper in fastapi/security/utils.py do?",
     "expected_answer": "It parses the Authorization header to extract the scheme and credentials (e.g., Bearer token).",
     "relevant_files": [{"path": "fastapi/security/utils.py", "note": "get_authorization_scheme_param"}],
     "evidence": "fastapi/security/utils.py provides get_authorization_scheme_param for parsing auth headers.",
     "abstain_expected": False},
    {"id": "cu-021", "repo": "fastapi", "category": "code_understanding", "difficulty": "medium",
     "question": "What is the purpose of the get_body_size_limit / get_body_limit_error helpers in fastapi/_body_limit.py?",
     "expected_answer": "They read the configured body size limit and construct the error raised when a request body exceeds it.",
     "relevant_files": [{"path": "fastapi/_body_limit.py", "note": "body limit helpers"}],
     "evidence": "fastapi/_body_limit.py provides body size limit retrieval and error construction.",
     "abstain_expected": False},
    {"id": "cu-022", "repo": "fastapi", "category": "code_understanding", "difficulty": "medium",
     "question": "What does the Iteration/contextmanager_in_threadpool helper in fastapi/concurrency.py enable?",
     "expected_answer": "It runs synchronous iterations/context managers in a threadpool to avoid blocking the event loop.",
     "relevant_files": [{"path": "fastapi/concurrency.py", "note": "contextmanager_in_threadpool"}],
     "evidence": "fastapi/concurrency.py provides threadpool context-manager helpers.",
     "abstain_expected": False},

    # --- Additional dependency analysis (fastapi) ---
    {"id": "da-013", "repo": "fastapi", "category": "dependency_analysis", "difficulty": "medium",
     "question": "What does fastapi/encoders.py import from datetime and decimal/enum/ipaddress, and for what purpose?",
     "expected_answer": "It imports datetime types, Decimal, Enum, and IP address types so jsonable_encoder can serialize them.",
     "relevant_files": [{"path": "fastapi/encoders.py", "note": "serialization type imports"}],
     "evidence": "encoders.py imports datetime/Decimal/Enum/IP types to support encoding them.",
     "abstain_expected": False},
    {"id": "da-014", "repo": "fastapi", "category": "dependency_analysis", "difficulty": "hard",
     "question": "How does fastapi/dependencies/utils.py obtain cached model fields and what helper from fastapi._compat does it use?",
     "expected_answer": "It uses get_cached_model_fields (and related _compat helpers) to retrieve/cached Pydantic model fields for dependency/signature processing.",
     "relevant_files": [{"path": "fastapi/dependencies/utils.py", "note": "get_cached_model_fields"}],
     "evidence": "dependencies/utils.py uses get_cached_model_fields from fastapi._compat.",
     "abstain_expected": False},
    {"id": "da-015", "repo": "fastapi", "category": "dependency_analysis", "difficulty": "medium",
     "question": "What does fastapi/applications.py import from fastapi.openapi.docs and what routes does it set up?",
     "expected_answer": "It imports Swagger/Redoc/OAuth2-redirect HTML helpers to set up documentation routes on the app.",
     "relevant_files": [{"path": "fastapi/applications.py", "note": "openapi docs imports"}],
     "evidence": "applications.py imports docs UI helpers from fastapi.openapi.docs to expose documentation routes.",
     "abstain_expected": False},

    # --- Additional debugging (fastapi) ---
    {"id": "db-008", "repo": "fastapi", "category": "debugging", "difficulty": "medium",
     "question": "What is the role of http_exception_handler in fastapi/exception_handlers.py?",
     "expected_answer": "It converts Starlette/FastAPI HTTP exceptions into JSON responses with the appropriate status code and detail.",
     "relevant_files": [{"path": "fastapi/exception_handlers.py", "note": "http_exception_handler"}],
     "evidence": "http_exception_handler renders HTTP exceptions as JSON responses.",
     "abstain_expected": False},

    # --- Additional multi-file (fastapi) ---
    {"id": "mf-012", "repo": "fastapi", "category": "multi_file", "difficulty": "hard",
     "question": "How do the docs UI helpers (openapi/docs.py), the OpenAPI schema utils (openapi/utils.py), and applications.py work together to serve /docs and /openapi.json?",
     "expected_answer": "applications.py sets up docs routes using helpers from openapi/docs.py and the schema from openapi/utils.py (get_openapi) to serve the OpenAPI JSON and UI pages.",
     "relevant_files": [
         {"path": "fastapi/openapi/docs.py", "note": "UI helpers"},
         {"path": "fastapi/openapi/utils.py", "note": "get_openapi"},
         {"path": "fastapi/applications.py", "note": "docs routes"},
     ],
     "evidence": "Docs UI, schema generation, and app route setup collaborate in the openapi and applications modules.",
     "abstain_expected": False},
    {"id": "mf-013", "repo": "fastapi", "category": "multi_file", "difficulty": "medium",
     "question": "Trace how an UploadFile (fastapi/datastructures.py) is handled in a request via dependencies/parsing and returned in a response.",
     "expected_answer": "UploadFile is a datastructure wrapping file streams; request parsing materializes it, and it can be read/written asynchronously; responses can stream it back.",
     "relevant_files": [
         {"path": "fastapi/datastructures.py", "note": "UploadFile"},
         {"path": "fastapi/routing.py", "note": "request handling"},
     ],
     "evidence": "UploadFile in datastructures.py is used in request parsing and response streaming in routing.",
     "abstain_expected": False},

    # --- Ambiguous / misleading / nonexistent (fastapi) ---
    {"id": "am-007", "repo": "fastapi", "category": "ambiguous", "difficulty": "medium",
     "question": "What is the best way to handle CORS in a FastAPI app?",
     "expected_answer": "This is somewhat open; a valid answer describes adding CORSMiddleware (fastapi/middleware/cors.py) with allowed origins/methods/headers.",
     "relevant_files": [],
     "evidence": "CORSMiddleware from fastapi/middleware/cors.py handles CORS configuration.",
     "abstain_expected": False},
    {"id": "am-008", "repo": "fastapi", "category": "misleading", "difficulty": "medium",
     "question": "Does FastAPI automatically persist data to a database?",
     "expected_answer": "No. FastAPI does not persist data; persistence requires explicit integration with a database/ORM.",
     "relevant_files": [],
     "evidence": "FastAPI has no built-in persistence.",
     "abstain_expected": False},
    {"id": "nx-008", "repo": "fastapi", "category": "nonexistent", "difficulty": "easy",
     "question": "What does the function fastapi.routing.undefined_route_handler do?",
     "expected_answer": "This function does not exist in fastapi/routing.py; the correct response is to state it cannot be found.",
     "relevant_files": [],
     "evidence": "No such function exists in fastapi/routing.py.",
     "abstain_expected": True},
    {"id": "nx-009", "repo": "fastapi", "category": "nonexistent", "difficulty": "medium",
     "question": "What is the return value of fastapi.concurrency.compute_concurrency_limit?",
     "expected_answer": "This function does not exist in fastapi/concurrency.py; the correct response is to state it cannot be found.",
     "relevant_files": [],
     "evidence": "No such function exists in fastapi/concurrency.py.",
     "abstain_expected": True},

    # --- CodeForge-AI (more) ---
    {"id": "cu-cf-007", "repo": "codeforge_ai", "category": "code_understanding", "difficulty": "easy",
     "question": "What is the purpose of the repository API endpoint that queries RAG for a repository?",
     "expected_answer": "It accepts a repository-scoped question (and optional provider), runs the RAG/adaptive pipeline, and returns a cited answer.",
     "relevant_files": [{"path": "app/api/repository_files.py", "note": "RAG query endpoint"}],
     "evidence": "repository_files.py exposes the repository RAG query endpoint.",
     "abstain_expected": False},
    {"id": "da-cf-004", "repo": "codeforge_ai", "category": "dependency_analysis", "difficulty": "medium",
     "question": "Which module provides the embedding model configuration used for semantic retrieval?",
     "expected_answer": "app/core/config.py defines the embedding provider/model settings (e.g., Ollama nomic-embed-text).",
     "relevant_files": [{"path": "app/core/config.py", "note": "embedding settings"}],
     "evidence": "config.py defines embedding provider/model configuration.",
     "abstain_expected": False},
    {"id": "nx-cf-004", "repo": "codeforge_ai", "category": "nonexistent", "difficulty": "easy",
     "question": "What does the function sync_the_universe_in_the_codebase do?",
     "expected_answer": "This function does not exist in the codebase; the correct response is to state it cannot be found.",
     "relevant_files": [],
     "evidence": "No such function exists in the codebase.",
     "abstain_expected": True},
    {"id": "mf-cf-004", "repo": "codeforge_ai", "category": "multi_file", "difficulty": "hard",
     "question": "How do the repository graph view, the AI assistant, and claim verification work together to give a grounded answer about a code symbol?",
     "expected_answer": "The user selects a graph node; the assistant queries the RAG pipeline for that node/context; the answer is synthesized and claim-verified against repository evidence before being returned with citations.",
     "relevant_files": [
         {"path": "frontend/src/views/RepositoryGraphView.tsx", "note": "graph view"},
         {"path": "app/agents/rag_graph.py", "note": "RAG pipeline"},
         {"path": "app/services/claim_verification.py", "note": "claim verification"},
     ],
     "evidence": "Graph view, RAG synthesis, and claim verification collaborate for grounded node answers.",
     "abstain_expected": False},

    # --- Reach 100 ---
    {"id": "cu-023", "repo": "fastapi", "category": "code_understanding", "difficulty": "easy",
     "question": "What is the HTTPBasic class in fastapi/security/http.py used for?",
     "expected_answer": "HTTPBasic implements HTTP Basic authentication, parsing the Authorization header into credentials.",
     "relevant_files": [{"path": "fastapi/security/http.py", "note": "HTTPBasic"}],
     "evidence": "fastapi/security/http.py defines HTTPBasic/HTTPDigest/HTTPBearer security schemes.",
     "abstain_expected": False},
    {"id": "cu-024", "repo": "fastapi", "category": "code_understanding", "difficulty": "medium",
     "question": "What does the ORJSONResponse.render method in fastapi/responses.py do?",
     "expected_answer": "It serializes content using orjson (falling back to ujson/json) and sets the response media type.",
     "relevant_files": [{"path": "fastapi/responses.py", "note": "ORJSONResponse.render"}],
     "evidence": "fastapi/responses.py defines ORJSONResponse/UJSONResponse render methods using fast JSON libs.",
     "abstain_expected": False},
    {"id": "da-016", "repo": "fastapi", "category": "dependency_analysis", "difficulty": "medium",
     "question": "What does fastapi/background.py import from fastapi.telemetry and what is it used for?",
     "expected_answer": "It imports _operation (telemetry) to instrument background task execution.",
     "relevant_files": [{"path": "fastapi/background.py", "note": "telemetry import"}],
     "evidence": "background.py imports telemetry _operation to instrument background tasks.",
     "abstain_expected": False},
    {"id": "db-009", "repo": "fastapi", "category": "debugging", "difficulty": "medium",
     "question": "What happens when a FastAPI dependency raises an HTTPException during solve_dependencies?",
     "expected_answer": "The HTTPException propagates/aborts request handling and is rendered by the HTTP exception handler with its status/detail.",
     "relevant_files": [
         {"path": "fastapi/dependencies/utils.py", "note": "solve_dependencies"},
         {"path": "fastapi/exception_handlers.py", "note": "http_exception_handler"},
     ],
     "evidence": "Dependency errors propagate to the exception handler which renders HTTP responses.",
     "abstain_expected": False},
    {"id": "mf-014", "repo": "fastapi", "category": "multi_file", "difficulty": "hard",
     "question": "How do routing.py, dependencies/utils.py, and exception_handlers.py combine to handle a request with a dependency that fails validation?",
     "expected_answer": "routing.py handles the request and solves dependencies; dependencies/utils.py may raise validation/dependency errors; exception_handlers.py renders them (422 for validation, the HTTP status for others).",
     "relevant_files": [
         {"path": "fastapi/routing.py", "note": "request handling"},
         {"path": "fastapi/dependencies/utils.py", "note": "dependency solving"},
         {"path": "fastapi/exception_handlers.py", "note": "error rendering"},
     ],
     "evidence": "Routing, dependency solving, and exception rendering collaborate to handle request errors.",
     "abstain_expected": False},
    {"id": "nx-010", "repo": "fastapi", "category": "nonexistent", "difficulty": "easy",
     "question": "What does the function fastapi.security.http.not_a_basic_auth do?",
     "expected_answer": "This function does not exist in fastapi/security/http.py; the correct response is to state it cannot be found.",
     "relevant_files": [],
     "evidence": "No such function exists in fastapi/security/http.py.",
     "abstain_expected": True},
]


CORRECTIONS_PATH = Path(__file__).with_name("dataset_corrections.json")


def load_corrections() -> dict:
    if not CORRECTIONS_PATH.exists():
        return {"version": "0.0.0", "corrections": []}
    return json.loads(CORRECTIONS_PATH.read_text(encoding="utf-8"))


def _apply_corrections(questions: list[dict]) -> list[dict]:
    corrections = load_corrections()
    by_id = {item["question_id"]: item for item in corrections.get("corrections", [])}
    corrected: list[dict] = []
    for question in questions:
        item = by_id.get(question["id"])
        if item is None:
            corrected.append(question)
            continue
        merged = dict(item["corrected"])
        merged["original"] = item["original"]
        merged["correction_id"] = item["correction_id"]
        merged["correction_version"] = corrections.get("version")
        corrected.append(merged)
    return corrected


def load_questions(apply_corrections: bool = False) -> list[dict]:
    questions = list(QUESTIONS)
    return _apply_corrections(questions) if apply_corrections else questions


def get_dataset_metadata() -> dict:
    corrections = load_corrections()
    return {
        "question_count": len(QUESTIONS),
        "correction_version": corrections.get("version"),
        "correction_count": len(corrections.get("corrections", [])),
        "corrections": corrections.get("corrections", []),
    }


if __name__ == "__main__":
    print(f"Defined {len(QUESTIONS)} questions")
    from collections import Counter

    print("By category:", dict(Counter(q["category"] for q in QUESTIONS)))
    print("By repo:", dict(Counter(q["repo"] for q in QUESTIONS)))
    print("Abstain-expected:", sum(1 for q in QUESTIONS if q["abstain_expected"]))
