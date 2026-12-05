# Project progress

## Completed milestones

### Day 1 — foundation

- FastAPI backend and React + TypeScript dashboard.
- Health endpoints, local Vite proxy, and development CORS.

### Day 2 — repository import

- Public GitHub URL validation and shallow bare cloning.
- Repository metadata and language detection.
- Imported content is not checked out or executed.

### Day 3 — persistent indexing and Code Explorer

- SQLite repository/file persistence, duplicate prevention, indexed-file APIs, and read-only previews.
- Hierarchical explorer, file search, language filters, syntax highlighting, and lazy loading.
- Strict shared filename eligibility: invalid UTF-8 paths, symlinks, submodules, and unsafe paths are excluded consistently.
- Verified 74 backend tests passing and a successful production frontend build on 2026-12-06.
- Remaining known limitation: imported repositories are public GitHub `HEAD` snapshots; non-UTF-8 filenames are intentionally unsupported.

### Day 4 — Tree-sitter code structure

- Added pinned Tree-sitter parsers for Python, JavaScript, and TypeScript, including TSX grammar selection.
- Extracted functions, classes, methods, imports, signatures, and source lines; malformed input reports errors while retaining partial symbols.
- Persisted file status and symbols in additive SQLite tables, tied to Git object IDs.
- Added per-file and repository indexing endpoints and a Code Explorer symbols panel with source-line navigation.
- Re-verified 84 backend tests passing and a successful production build on 2026-12-06.
- Frontend lint completes with no errors; it reports three React effect-state warnings in the Code Explorer.
- Latest main and lazy Code Explorer JavaScript assets: 244.24 kB and 133.71 kB.

### Day 5 — local repository code search

- Added persistent per-repository search documents keyed to indexed file revisions.
- Added explicit search-index and ranked search APIs backed by SQLite and local BM25-style text ranking.
- Search normalizes camelCase, snake_case, paths, source text, and stored symbol metadata.
- Added a Search view with repository selection, index building, ranked snippets, source lines, and revision filtering.
- Verified 88 backend tests passing and a successful production frontend build on 2026-12-06.
- Frontend lint completes with no errors; the existing three Code Explorer effect-state warnings remain.
- This milestone is lexical code search, not embedding-based semantic retrieval. Qdrant and model embeddings remain future work.

### Day 6 — evidence-grounded repository assistant

- Added a read-only assistant endpoint that searches indexed repository context and returns source evidence with file and line locations.
- Added an Assistant dashboard view for repository selection and evidence-backed questions.
- No model provider, prompt sending, code generation, or repository modification is connected.
- Verified 90 backend tests passing and a successful production frontend build on 2026-12-06.
- External LLM credentials and embedding services remain optional future integrations.

### Day 7 — repository workflow plans

- Added deterministic read-only plans for debugging, refactoring, and test workflows.
- Workflow plans reuse indexed search matches and do not execute or modify repository code.
- Added a Workflows dashboard view for repository, workflow kind, and behavior/symbol selection.
- Verified 93 backend tests passing and a successful production frontend build on 2026-12-06.
- LangGraph, model-backed workflow generation, and code/test execution remain future work.

### Day 8 — approval-gated workflow runs

- Added persistent workflow runs with pending, approved, rejected, and cancelled states.
- Added explicit approve/reject decisions and an Activity dashboard showing the audit trail.
- Workflow approval changes only persisted state; it does not execute commands, edit files, or run imported code.
- Verified 94 backend tests passing and a successful production frontend build on 2026-12-06.
- Full orchestration, LangGraph, execution, and modification workflows remain future work.

### Day 9 — workspace evaluation

- Added a local evaluation summary covering repositories, indexed/readable/analyzed files, symbols, search documents, and workflow runs.
- Exposed the summary in the workspace Overview and through a read-only API.
- Verified 95 backend tests passing and a successful production frontend build on 2026-12-06.

### Day 10 — final local integration

- Integrated repository import, file preview, structure parsing, code search, evidence-grounded assistant, workflow plans, approvals, activity, and workspace coverage across FastAPI and React.
- Preserved the minimal dark developer-tool UI and read-only Git/source boundaries.

### Day 11 — production hardening status

- Completed local health checks, restricted development CORS, bounded source retrieval, strict Git filename validation, and explicit approval state.
- Authentication, a shared database, deployment configuration, and multi-user authorization remain future work.

### Day 12 — safe execution boundary

- Repository code is never checked out or executed; workflow runs can only remain pending, approved, or rejected.
- Docker isolation and command execution require a separate design and system approval.

### Day 13 — external model boundary

- Local code search and evidence-grounded assistance are implemented without model credentials.
- Embeddings, Qdrant, LangGraph, and external LLM providers remain unavailable until explicitly configured and reviewed.

### Day 14 — verification and remaining limitations

- Verified the complete backend suite and production frontend build after final integration.
- Remaining work is external and security-sensitive: model credentials, embedding/vector infrastructure, Docker sandboxing, deployment, and authentication.

### Day 15 — configurable AI providers and hybrid RAG foundation

- Added environment-backed configuration for Ollama and OpenAI-compatible LLM and embedding providers.
- Added real HTTP embedding generation and persistent SQLite embedding chunks keyed to repository paths and Git object revisions.
- Added provider/Qdrant health reporting; no provider is reported available unless a live probe succeeds.
- Added hybrid retrieval that combines lexical ranking with cosine similarity over real embeddings when embeddings are indexed.
- Added optional Qdrant HTTP collection, point upsert, filtered search, and graceful lexical fallback.
- Added repository RAG responses with source citations and explicit retrieval modes.
- Added provider, embedding-index, and RAG API/UI integration.
- Verified 98 backend tests passing and a successful production frontend build on 2026-12-06.
- Ollama, Docker, and Qdrant services are not installed or running in the current environment.
- Live model synthesis, real embeddings, and Qdrant retrieval remain externally blocked until a provider/service is started.

### Day 16 — live Ollama and LangGraph integration

- Installed Ollama `0.40.21` in the local environment and verified live model and embedding APIs.
- Verified `qwen2.5-coder:7b` chat synthesis and `nomic-embed-text` 768-dimensional embeddings.
- Indexed 159 real embedding chunks for the imported CodeForge-AI repository.
- Verified live hybrid RAG through FastAPI with citations and `retrieval_mode="hybrid"` under Ollama synthesis.
- Added pinned LangGraph `1.2.25` and a live retrieve/synthesize graph at `/rag/query`.
- Verified 99 backend tests passing and the production frontend build succeeding.
- Docker Desktop installation was attempted but blocked by an elevated installer exit code; Qdrant container startup was not performed.
- Qdrant and Docker sandbox execution remain external blockers. No host execution of imported repository code is enabled.

### Day 17 — LangGraph review-only agent drafts

- Added LangGraph orchestration for debugging, refactoring, and test-generation drafts.
- Added `/workflow/draft` to retrieve repository evidence, synthesize a model-backed draft, and return citations.
- The dashboard Workflows view now requests a review-only AI draft alongside deterministic steps.
- Drafts are never applied to files and are never executed.
- Verified 102 backend tests passing and a successful production frontend build.
- Live Ollama generated a grounded debugging draft from eight imported-repository evidence matches.
- Generated drafts for newly unimported/current-worktree terms correctly report no evidence instead of inventing matches.
