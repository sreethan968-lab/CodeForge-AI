# Architecture

CODEFORGE AI is a local React/Vite frontend with a FastAPI service, SQLite metadata, and bare Git snapshots. Optional AI services are accessed over configured HTTP APIs.

```text
Browser
  -> Vite (127.0.0.1:5173, /api proxy)
       -> FastAPI (127.0.0.1:8000)
            -> public GitHub (HTTPS, explicit import/refresh)
            -> SQLite (workspace/codeforge.db)
            -> bare repositories (workspace/repositories/<id>)
            -> Ollama or OpenAI-compatible chat/embedding provider
            -> optional Qdrant (not live-verified)
```

The backend restricts direct CORS access to local Vite origins. The frontend and API are intended for a single local user; authentication and multi-user authorization are not implemented.

## Backend responsibilities

| Area | Responsibility |
| --- | --- |
| `app/api` | Repository import/browse/refresh, search, embeddings, RAG, workflow approvals, health and provider status |
| `app/core/config.py` | Environment-based provider endpoints, model, context limits, and local CORS |
| `app/core/database.py` | SQLite schema initialization and additive column migrations |
| `app/models` | Typed request/response data contracts |
| `app/services/repository_service.py` | Validate public GitHub URLs and import shallow bare snapshots |
| `app/services/repository_refresh.py` | Compare remote commit, stage clone, swap snapshot, transactionally update metadata, and reindex changed paths |
| `app/services/file_indexer.py`, `file_reader.py` | Scan tracked Git blobs and retrieve bounded previews without checkout |
| `app/services/code_parsing`, `symbol_indexer.py` | Parse Python/JavaScript/TypeScript source with Tree-sitter and persist symbols |
| `app/services/search_indexer.py` | SQLite-backed BM25-style source and symbol search |
| `app/services/ai_provider.py` | Validated provider HTTP requests, real embeddings/chat calls, and optional Qdrant APIs |
| `app/services/embedding_indexer.py` | Incremental embedding persistence and repository/revision-scoped hybrid retrieval |
| `app/services/citation_validation.py` | Remove model citations outside retrieved path/line evidence and add source references if omitted |
| `app/agents/rag_graph.py` | LangGraph retrieval and optional LLM synthesis with latency/context measurements |
| `app/agents/workflow_graph.py` | LangGraph retrieve/draft flow for debug, refactor, and test requests |
| `app/services/workflow_storage.py` | Persist human review records, decisions, and the draft text |
| `app/services/evaluation_service.py` | Report local workspace coverage counts |

## Data and indexing

SQLite is stored at `workspace/codeforge.db`; public bare clones live at `workspace/repositories/<repository-id>`. Both are ignored by Git. Additive migrations preserve existing data, including repository `head_commit` and workflow draft details.

Only regular tracked blobs at a repository's indexed commit are eligible. The indexer excludes unsafe paths, symlinks, submodules, invalid UTF-8 filenames, and files that cannot be safely previewed. Source previews are bounded to 1 MiB. Imported code is never checked out or executed.

Refresh is explicit. A status request resolves the selected remote branch's latest commit. A refresh stages a fresh shallow bare clone, computes path/object-ID deltas, and swaps the local bare repository. Repository and tracked-file metadata update in a SQLite transaction. If that transaction fails, the previous Git snapshot is restored. Changed/deleted file foreign-key cascades invalidate stale symbols, search documents, and SQLite embeddings. Changed readable files are reindexed; Qdrant stale points are deleted when that service is reachable. Optional reindex failures are returned as warnings rather than hiding a successful snapshot update. Git renames are represented as delete plus add.

## Retrieval and generation

Keyword retrieval ranks SQLite search documents. Embedding indexing requests vectors from the configured provider and stores vector JSON with repository path, Git object ID, provider/model, chunk line range, and dimensions. Hybrid retrieval combines lexical results with cosine similarity from SQLite, or filtered Qdrant search when Qdrant responds. Results are filtered against the current indexed object ID before returning evidence.

The verified local configuration used Ollama `qwen2.5-coder:7b` for chat and `nomic-embed-text` for 768-dimensional vectors. These are configuration-dependent facts, not application defaults. The default local-model limits are 4,096 context tokens, 256 output tokens, and 12,000 retrieved-context characters; `.env` can override them.

RAG uses LangGraph retrieve and synthesize nodes. Retrieval and generation durations, context character count, and source citations are returned. Citation checking verifies cited file paths and line numbers against retrieved chunks; it cannot prove that every natural-language assertion is correct.

Qdrant integration can create and validate a cosine collection, upsert points, search with repository/provider/model filters, and remove stale paths during refresh. It falls back to local SQLite retrieval when unavailable. The integration is not declared operational until an actual Qdrant instance passes live collection, dimension, insertion, and filtered retrieval checks. Docker Desktop is currently blocked on administrator-required installation.

## Browser and review boundaries

The React UI provides import/browse, explicit refresh, keyword/semantic search, RAG answers with source evidence, workflow drafts, provider status, and approval history. Refactoring output is a proposal; generated test cases are text only. Approving a record changes its status and does not apply or execute its contents.

## Security boundaries

- Imported content remains untrusted and is read through Git object IDs.
- Repository remotes are normalized to public HTTPS GitHub URLs; Git subprocesses do not invoke a shell or prompt for credentials.
- Provider URLs reject embedded credentials. Plain HTTP is allowed only for loopback; remote endpoints must use HTTPS.
- Configured remote LLMs receive prompts and retrieved source snippets. Local Ollama is available to keep that data on-device.
- No command runner, host execution, patch application, deployment, or automatic test execution exists.
- Docker sandboxing, authentication, and shared storage require separate implementation and security validation.

## Verification state

Backend tests and frontend type-check/build run in CI. The small retrieval evaluator measures retrieval against caller-supplied expected paths; it is not a broad quality benchmark. Qdrant and a secure execution sandbox remain external blockers.
