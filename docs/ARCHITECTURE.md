# Architecture

CODEFORGE AI is a local React/Vite frontend with a FastAPI service, SQLite metadata, and bare Git snapshots. Optional AI services are accessed over configured HTTP APIs.

```text
Local:
  Browser -> Vite (/api proxy) -> FastAPI -> GitHub, SQLite, bare clones, optional AI/Qdrant

Render (configured, not deployed):
  Public synthetic demo in static React site (no API calls)
  Authenticated app -> FastAPI (exact CORS + host allowlists)
                       -> ephemeral filesystem (/tmp/codeforge-data)
                       -> optional hosted AI provider (disabled by default)
```

Local CORS defaults are limited to Vite origins. The Render API requires a strong configured token at startup, restricts CORS and Host headers, and issues a short-lived HttpOnly cookie for the frontend session. The public static demo contains only synthetic data and does not call the API. This is single-owner access, not multi-user authorization.

## Backend responsibilities

| Area | Responsibility |
| --- | --- |
| `app/api` | Repository import/browse/refresh, search, embeddings, RAG, workflow approvals, health and provider status |
| `app/core/config.py` | Environment-based provider endpoints, model, resource limits, storage path, and CORS/host allowlists |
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
| `app/services/graph_service.py` | Build the repository intelligence graph from indexed symbols and git blobs (files, functions, classes, methods, imports, calls, tests) with resolved/unresolved edges and a revision-aware cache |
| `app/services/graph_store.py` | Separate SQLite cache keyed by repository HEAD plus the full file object-ID set; invalidation after refresh |
| `app/models/graph.py` | Typed graph node/edge/data/statistic models |
| `app/agents/rag_graph.py` | LangGraph retrieval and optional LLM synthesis with latency/context measurements |
| `app/agents/workflow_graph.py` | LangGraph retrieve/draft flow for debug, refactor, and test requests |
| `app/services/workflow_storage.py` | Persist human review records, decisions, and the draft text |
| `app/services/evaluation_service.py` | Report local workspace coverage counts |
| `app/api/phase63.py` | Phase 6.3 summary, human review queue, decision, and CSV export API |
| `evaluation/phase63/` | Saved-answer verification, architecture comparisons, dataset-quality analysis, isolated challenge data, cold/warm performance, paired bootstrap validation, and review API tests |
| `app/api/phase63.py` | Phase 6.3 summary, architecture comparison, human review queue, decision, and CSV export API |
| `mcp_server/` | Separate default-disabled read-only MCP server with stdio/Streamable HTTP, allowlist/secret boundaries, and local/HTTP client tests |
| `frontend/src/views/ResearchValidationView.tsx` | Phase 6.3 validation dashboard, review queue, rubric/decision workflow, and CSV export |

The Phase 6.3 review decisions are stored in a separate SQLite database at
`evaluation/reviews/reviews.db` (table `reviews`, keyed by experiment/suite/question/
architecture) so human answer-correctness labels remain distinct from the frozen retrieval
index and from automated proxy scores. The review queue joins the 900 saved Phase 6.2 rows
with fresh claim-verification evidence; it never writes proxy scores as human rubrics. The
Phase 6.2 experiment artifacts remain under `evaluation/results/phase6.2/`, with the
canonical report regenerated from the committed JSONL. Phase 7.1 also adds a compatibility
middleware so direct `/api/evaluation/*` requests and the Vite/production `/api` proxy both
resolve, and it extends the human review API to reject unknown/duplicate keys while retaining
separate persistence and CSV export. The Phase 6.3 report now reports development and held-out
rows separately, and architecture-specific claim comparisons use the same fresh 900-row
verification pass for every architecture.

## Capability classification

Implemented:
- Read-only import/browse/refresh, indexed-file/blob access, explicit revision checks, and Tree-sitter analysis for Python/JavaScript/TypeScript (including TSX), with unsupported/error statuses.
- SQLite BM25-style lexical search, provider-generated embeddings, revision-scoped SQLite embedding chunks, optional Qdrant, and hybrid lexical/semantic retrieval.
- LangGraph adaptive RAG with retrieval, synthesis, deterministic claim verification, citation validation, bounded retries, targeted symbol retrieval, and evidence-based abstention.
- Revision-cached static repository graph with deduplication and resolved/unresolved edges, rendered in Sigma.js/Graphology.
- Deterministic read-only workflow plans and review-only LangGraph debug/refactor/test drafts with persistent pending/approved/rejected/cancelled states; approval changes state only and never executes/applies patches.
- Phase 6.3 claim verification, architecture comparisons, dataset-quality/challenge analyses, performance/statistical validation, and the human review API/UI.
- A separate default-disabled eight-tool read-only MCP server with allowlist, secret redaction/path protection, and local Ollama-only explanations.

Provider-dependent:
- Ollama, OpenAI/OpenAI-compatible chat/embeddings, and Qdrant require explicit configuration and, where probed, availability.
- `/rag/query` explicit provider selection is validated against that provider. Unavailable explicit providers fail instead of falling back; paid providers are never selected implicitly.
- `EMBEDDING_PROVIDER_LOCKED_TO_OLLAMA=true` (default) rejects remote embedding providers before HTTP, preserving local Nomic embeddings.

Disabled by default:
- Cloud/OpenAI LLM use, remote embeddings under the local-only lock, the separate MCP server, live Qdrant operation, and Docker sandbox execution.

Experimentally evaluated:
- Hybrid/adaptive RAG, embeddings/retrieval, claim verification, workflow drafts, graph metrics, and Phase 6.2/6.3 analyses were evaluated locally; results are comparisons, not production-accuracy claims. Provider/OpenAI HTTP boundaries are mock-tested in unit tests; live local behavior is integration/evaluation evidence.

Unimplemented:
- Autonomous tool use, code execution, sandboxing, patch/test execution, background/multi-agent orchestration, a general LLM hallucination scorer, a required external vector database, default cloud OpenAI, public deployment/OAuth/ChatGPT connector, and a broad new evaluation harness beyond the existing Phase 6.2/6.3 scripts.

## Health and readiness

`/health` is liveness only. `/ready` checks SQLite connectivity and required schema tables and returns 503 when unavailable. Render's health check uses `/ready`; the API pins Python 3.13.15 and explicitly enables the local-embedding lock. Upstream `70431ef`/`31a7ad7` Render hostname fixes were merged locally (`-jqs7`); no deployment was run.

## MCP server boundary

`mcp_server/` is a separate process, not part of the FastAPI app. It reuses repository metadata,
indexed symbols/files, the graph builder, hybrid retrieval, Adaptive RAG, and deterministic claim
verification, but only exposes read-only tools. Authorization is an explicit repository allowlist;
secret paths are excluded/redacted; Streamable HTTP requires a bearer token and loopback binding
unless remote access is explicitly authorized with host/origin settings. The server is disabled by
default and never exposes Ollama or local databases directly. The actual stdio server and its eight read-only tools are covered by regression tests. ChatGPT OAuth 2.1/resource-server integration and genuine connector/tunnel/plugin discovery were not available or verified; the current static bearer token is for authorized local/trusted clients only.

## Data and indexing

By default, SQLite is stored at `workspace/codeforge.db`; public bare clones live at `workspace/repositories/<repository-id>`. `CODEFORGE_DATA_DIR` relocates both paths. The free Render Blueprint sets it to `/tmp/codeforge-data`, which is ephemeral and can be lost on restart or spin-down. Additive migrations preserve existing data while it remains available, including repository `head_commit` and workflow draft details.

Only regular tracked blobs at a repository's indexed commit are eligible. The indexer excludes unsafe paths, symlinks, submodules, invalid UTF-8 filenames, and files that cannot be safely previewed. Source previews are bounded to 1 MiB. Imported code is never checked out or executed.

Refresh is explicit. A status request resolves the selected remote branch's latest commit. A refresh stages a fresh shallow bare clone, computes path/object-ID deltas, and swaps the local bare repository. Repository and tracked-file metadata update in a SQLite transaction. If that transaction fails, the previous Git snapshot is restored. Changed/deleted file foreign-key cascades invalidate stale symbols, search documents, and SQLite embeddings. Changed readable files are reindexed; Qdrant stale points are deleted when that service is reachable. Optional reindex failures are returned as warnings rather than hiding a successful snapshot update. Git renames are represented as delete plus add.

## Retrieval and generation

Keyword retrieval ranks SQLite search documents. Embedding indexing requests vectors from the configured provider and stores vector JSON with repository path, Git object ID, provider/model, chunk line range, and dimensions. Hybrid retrieval combines lexical results with cosine similarity from SQLite, or filtered Qdrant search when Qdrant responds. Results are filtered against the current indexed object ID before returning evidence. BM25 indexes are cached by repository and revision, embedding availability probes are cached, embedding requests are batched, and similarity retrieval uses a NumPy matrix with a pure-Python fallback.

The verified local configuration used Ollama `qwen2.5-coder:7b` for chat and `nomic-embed-text` for 768-dimensional vectors. These are configuration-dependent facts, not application defaults. The default local-model limits are 4,096 context tokens, 256 output tokens, and 12,000 retrieved-context characters; `.env` can override them.

`/rag/query` takes an optional provider. An explicit provider is resolved and probed/configured independently; if it is unavailable, the request fails rather than falling back to another provider. The default provider remains `none` unless configured. When `EMBEDDING_PROVIDER_LOCKED_TO_OLLAMA=true` (default), embedding generation and availability checks reject OpenAI/OpenAI-compatible embedding providers before any HTTP request, preserving local Nomic embeddings. The lock can be disabled only with explicit authorization; disabling it permits configured OpenAI-compatible embeddings.

RAG uses LangGraph retrieve and synthesize nodes. Retrieval and generation durations, context character count, and source citations are returned. Citation checking verifies cited file paths and line numbers against retrieved chunks; it cannot prove that every natural-language assertion is correct. The adaptive path can add targeted symbol retrieval, bounded verification/retries, and evidence-based abstention. Claim verification extracts file, symbol, line-range, import, and snippet claims and checks them against the indexed snapshot; it distinguishes a verified absence in a parsed file from incomplete indexing, and behavioral-only claims remain non-blocking.

Qdrant integration can create and validate a cosine collection, upsert points, search with repository/provider/model filters, and remove stale paths during refresh. It falls back to local SQLite retrieval when unavailable. The integration is not declared operational until an actual Qdrant instance passes live collection, dimension, insertion, and filtered retrieval checks. Docker Desktop is currently blocked on administrator-required installation.

## Repository intelligence graph

The `/repositories/{id}/graph` endpoint builds a visualization graph from existing indexed data only. It creates file nodes for readable tracked files and symbol nodes for indexed functions, classes, methods, and imports. Edges model `contains` (file-to-symbol), `imports` (import-to-resolved-definition-or-module), `calls` (function-to-function from statically resolvable direct calls), and `tests` (test-to-referenced-symbols). Import and call resolution read source through Git blob object IDs (no checkout) and only emit edges when the target symbol or module is found in the repository; otherwise the edge is marked `resolved: false`. The graph builder never fabricates nodes or connections. The frontend renders the graph with Sigma.js/Graphology (WebGL) in dark monochrome with purple function/class clusters, force-directed layout, zoom/pan, node inspection, search and filters, and optional per-node adaptive-RAG queries routed through the existing claim-verification pipeline.

## Browser and review boundaries

The React UI provides import/browse, explicit refresh, keyword/semantic search, RAG answers with source evidence, workflow drafts, provider status, and approval history. Refactoring output is a proposal; generated test cases are text only. Approving a record changes its status and does not apply or execute its contents.

## Security boundaries

- Imported content remains untrusted and is read through Git object IDs.
- Repository remotes are normalized to public HTTPS GitHub URLs; Git subprocesses do not invoke a shell or prompt for credentials.
- Provider URLs reject embedded credentials. Plain HTTP is allowed only for loopback; remote endpoints must use HTTPS.
- Configured remote LLMs receive prompts and retrieved source snippets. Hosted AI is disabled by default; provider keys belong only in the backend environment.
- No command runner, host execution, patch application, or automatic test execution exists. Render configuration exists, but no deployment has been run.
- The Render Blueprint uses native Python and a static frontend; Docker remains optional. The backend API remains single-owner; the MCP server adds an explicit repository allowlist but does not implement multi-user backend authorization.
- Rate limits are in-memory and per instance; this deployment uses one API instance because its SQLite and clone storage share a disk.
- The separate MCP server is disabled by default, uses stdio/local mode by default, requires a bearer token and loopback binding for HTTP unless remote access is explicitly authorized, and exposes only read-only tools. It excludes/redacts secrets and does not expose Ollama or local databases. Production ChatGPT OAuth/resource-server integration and genuine ChatGPT connectivity are not claimed.

## Verification state

Backend tests and frontend type-check/build run in CI. Verified coverage includes graph revision caching/refresh invalidation, the `/api/evaluation` compatibility middleware, review API validation/persistence/CSV export, the MCP disabled/default/allowlist/secret/HTTP-auth/stdio/HTTP paths, and a real local MCP client. The small retrieval evaluator measures retrieval against caller-supplied expected paths; it is not a broad quality benchmark. Qdrant and a secure execution sandbox remain external blockers. Genuine ChatGPT connector connectivity is not claimed.
