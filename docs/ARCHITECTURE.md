# Architecture

CODEFORGE AI currently runs as a local React frontend and FastAPI backend. Vite proxies browser `/api` requests to FastAPI during development.

```text
Browser
  -> Vite (127.0.0.1:5173)
       /api/health -> FastAPI (127.0.0.1:8000/health)
       /api/repositories -> FastAPI repository and structure APIs
            -> SQLite (workspace/codeforge.db)
            -> bare Git clones (workspace/repositories/<repository-id>)
```

The backend permits local Vite development origins for direct API access. Credentials are not enabled. The API does not expose a route to run imported code.

## Backend modules

| Module | Responsibility |
| --- | --- |
| `app/main.py` | Create the FastAPI app, initialize SQLite on startup, configure CORS, and attach route groups |
| `app/api` | Health, repository import/metadata, indexed-file, source-content, and code-structure routes |
| `app/core/config.py` | Environment-backed non-secret settings and local CORS origins |
| `app/core/database.py` | SQLite connection handling and schema initialization |
| `app/models` | Pydantic request and response models |
| `app/services/repository_service.py` | Validate public GitHub URLs and create shallow bare Git clones |
| `app/services/file_scanner.py` | Scan tracked files and count detected languages |
| `app/services/file_indexer.py` | Index Git tree metadata, object IDs, file sizes, and preview eligibility |
| `app/services/file_reader.py` | Read bounded UTF-8 source content from Git objects without checking out files |
| `app/services/*_storage.py` | Persist and query repository and indexed-file metadata |
| `app/services/code_parsing` | Tree-sitter parser registry and Python, JavaScript, and TypeScript adapters |
| `app/services/symbol_indexer.py` | Parse eligible source files on request and persist analysis results |
| `app/services/search_indexer.py` | Build and rank a local source/symbol search index using BM25-style matching |
| `app/services/assistant_service.py` | Return deterministic repository-grounded evidence without an external model |
| `app/services/evaluation_service.py` | Summarize local repository, indexing, symbol, search, and workflow coverage |
| `app/services/ai_provider.py` | Call Ollama/OpenAI-compatible chat and embedding APIs and optional Qdrant |
| `app/services/embedding_indexer.py` | Persist real provider embeddings, cosine retrieval, hybrid ranking, and RAG citations |
| `app/agents/rag_graph.py` | LangGraph retrieve/synthesize orchestration without code or command execution |
| `app/agents/workflow_graph.py` | LangGraph review-only debug, refactor, and test draft orchestration |
| `app/agents`, `app/rag` | Reserved; no agent runtime or retrieval pipeline |

Repository metadata, indexed paths, per-file analysis, and extracted symbols are stored in SQLite tables with a case-insensitive unique repository URL and cascading foreign keys. Structure indexing adds tables without replacing repository or file data. The database is local at `workspace/codeforge.db`. Bare clones are stored separately under `workspace/repositories/`; neither location is tracked by Git.

Imports fetch a single branch at shallow depth into a bare Git repository. The indexer reads the committed `HEAD` tree. It only records regular tracked files; it does not inspect untracked working files, checkout repository content, or execute code.

File previews are retrieved by Git object ID. The service rejects known binary extensions, content containing NUL bytes, invalid UTF-8, and content larger than 1 MiB. File metadata can still be listed when content is not previewable.

Structure analysis is opt-in through the per-file or repository indexing endpoint. Only readable indexed files with a registered parser are parsed. The adapters extract basic functions, classes, methods, imports, signatures, and line locations; malformed source retains partial symbols with an explicit error status. Parsed results are associated with the Git object ID, so a changed indexed file is reported as stale rather than showing outdated symbols. Parsing never executes repository code.

The scanner and indexer share Git-tree entry validation. Only regular blob files with safe repository-relative paths and strict UTF-8 filenames are eligible; symlinks, submodules, invalid UTF-8 names, and unsafe paths are excluded from both counts and indexed records. Valid Unicode filenames are preserved as-is, with no replacement decoding that could merge distinct paths.

## Frontend

The frontend is a React + TypeScript Vite application. The repository view calls the repository and file APIs, builds a hierarchical tree, and offers path search and language filtering. The lazy-loaded Code Explorer provides PrismLight source highlighting, line numbers, clipboard support, and a symbols panel that can index structure and navigate to extracted source lines. On smaller screens the explorer stacks the file tree above the code viewer.

Assistant, analysis, test execution, and activity views remain placeholders. No model provider, semantic index, editor, or code-writing action is connected.

## Security boundaries

- Imported content is untrusted and is never executed by the application.
- Cloning is performed with Git's bare mode and protocol restricted to HTTPS; interactive credential prompts and redirects are disabled.
- Source is read from a stored Git object ID after looking up indexed metadata, rather than from an arbitrary filesystem path.
- Preview size and text encoding are checked before content is returned.
- Local database files, bare clones, virtual environments, and generated frontend output are ignored by Git.

## Planned components

These are future work, not dependencies or current code paths:

| Component | Intended role |
| --- | --- |
| Code embeddings and Qdrant | Semantic code retrieval |
| LangGraph | Multi-step software engineering workflows |
| LLM APIs | Model-backed assistance with explicit configuration |
| PostgreSQL | Optional shared metadata storage |
| Docker sandbox and human approval | Isolate and gate execution or modifications |
| Evaluation harness | Measure future agent behavior |
