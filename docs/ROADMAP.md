# Roadmap

## Day 1 — foundation

- FastAPI service, React + TypeScript dashboard, Vite development proxy, and restricted development CORS
- Health and service identity endpoints
- Windows local startup guidance and backend tests

## Day 2 — repository import

- Public GitHub URL validation and shallow bare Git import
- Repository metadata and language statistics
- Read-only import boundary; imported repository code is not executed

## Day 3 — persistent indexing and Code Explorer

- SQLite persistence for repository and indexed-file metadata
- Case-insensitive duplicate URL prevention
- Tracked-file indexing, language detection, and bounded source retrieval
- Hierarchical explorer with path search, language filtering, and syntax-highlighted previews
- Binary and oversized source rejection

## Day 4 — Tree-sitter code structure (implemented)

- Pinned Tree-sitter core and Python, JavaScript, and TypeScript grammars.
- Added parser registry and language adapters, including TSX parsing.
- Extract functions, classes, methods, imports, signatures, and source locations; retain partial symbols and explicit status on parse errors.
- Persist file analysis and symbols additively in SQLite, keyed by file revision.
- Added per-file and repository structure indexing APIs plus a Code Explorer symbols panel with source-line navigation.
- Verified with the backend test suite and production frontend build.

Parsing and indexing do not execute repository code.

## Later — design review required

1. Qdrant validation and Docker elevation. Ollama, SQLite embeddings, live hybrid RAG, and LangGraph are implemented.
2. Model-driven repository workflow orchestration is implemented for review-only retrieve/draft flows; patch application and command execution remain blocked.
3. Docker sandboxed execution and human-approved code/command modifications.
4. Authentication, PostgreSQL, deployment, and evaluation against production workloads.
2. Repository-aware debugging, refactoring, and test-generation workflows using LangGraph and an explicitly configured model provider.
3. Human approval before applying modifications or executing commands.
4. Isolated execution, potentially using a Docker sandbox.
5. Evaluation harness for future agent behavior.

These are plans, not installed technologies or current capabilities. Each requires a separate design and safety review before implementation.
