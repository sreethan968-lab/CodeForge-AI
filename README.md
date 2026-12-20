# CODEFORGE AI

CODEFORGE AI is a repository-aware developer workspace. It imports public GitHub repositories as read-only bare snapshots, indexes source and symbols, and provides keyword/embedding retrieval, configurable AI assistance, and review-only debugging, refactoring, and test drafts.

## What works

- **Repository snapshots:** HTTPS public GitHub import, persistent SQLite metadata, indexed commit display, remote revision checks, and explicit staged refreshes. Refresh updates changed files and derived indexes, removes deleted-file metadata, and retains rollback of the Git snapshot if the database update fails.
- **Read-only source understanding:** safe tracked-file indexing, bounded UTF-8 previews, and opt-in Tree-sitter parsing for Python, JavaScript, and TypeScript.
- **Search:** SQLite BM25-style keyword search and provider-generated embeddings. Hybrid search combines these sources and falls back to local SQLite embeddings when Qdrant is unavailable.
- **Repository assistant:** LangGraph retrieval and synthesis through the configured LLM, source citations checked against retrieved paths and line ranges, and retrieval/generation/context measurements.
- **Repository intelligence map:** interactive Sigma.js/Graphology visualization of files, functions, classes, imports, calls, and test relationships with resolved/unresolved edge marking, node inspection, search/filters, and per-node adaptive-RAG queries.
- **Review-only workflows:** LangGraph debug, refactor, and test drafts; drafts and decisions can be retained in the approval log. Approval does not execute commands, apply patches, or run generated tests.
- **Provider and resource status:** configurable local Ollama or hosted OpenAI-compatible endpoints. Hosted provider credentials remain server-side.

## Not verified or not enabled

- **Qdrant:** integration code supports collection setup, dimension checks, point insertion, filtered search, and refresh cleanup, but a live Qdrant instance has not been verified. See [manual Windows setup](#optional-qdrant-on-windows).
- **Execution and patch application:** intentionally disabled. Imported repository code is never executed on the host. A secured sandbox has not been installed or validated.
- **Evaluation:** a four-architecture research benchmark (LLM-only, semantic RAG, hybrid RAG, adaptive hybrid RAG with claim verification) plus ablation studies over 100 grounded repository questions, run with real local Ollama inference. The full Phase 6.2 run completed 900 saved rows (400 benchmark + 500 ablations) across 9 experiment/suite configurations, and Phase 6.3 verified all 900 saved answers with deterministic claim checks (735 verified, 165 no-claims, 0 errors; 3,518 claims), added architecture-specific unsupported-rate comparisons, dataset-quality/challenge analyses, cold/warm performance, paired question-level bootstrap validation, and a human answer-correctness review API/UI. The 156-example labelled verifier evaluation (88 dev / 68 held-out) measures supported/contradicted/insufficient-evidence claims. Results are reproducible local comparisons, not statistically powered production-accuracy claims; human correctness requires explicit review and is not inferred from automated scores.
- **Render deployment:** a Blueprint is configured but not deployed or live-verified. API data is owner-token protected; user accounts, roles, and multi-user authorization are not implemented.

## Requirements

- Windows PowerShell, Git, Python 3.13, and Node.js 22.
- Ollama is optional for the application, but required for the locally verified chat and embedding features. A 6 GB RTX 3060 / 16 GB RAM setup should start with the checked-in 4,096-token context and 256-token output defaults. Larger contexts consume additional memory and may cause inference failures.
- Remote OpenAI-compatible endpoints require explicit configuration and credentials; remote provider URLs must use HTTPS. Prompts and retrieved source snippets are sent to whichever LLM endpoint is configured.

## Setup

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item .env.example .env
```

For local Ollama, set `LLM_PROVIDER=ollama` and `EMBEDDING_PROVIDER=ollama` in `.env`, then install/start Ollama and fetch the models:

```powershell
ollama pull qwen2.5-coder:7b
ollama pull nomic-embed-text
```

Start the backend from the repository root:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

In another PowerShell window:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open `http://127.0.0.1:5173`. The Vite `/api` proxy forwards to FastAPI on `127.0.0.1:8000`. Local database and bare repositories are under the ignored `workspace\` directory. Do not commit `.env`, databases, model files, or cloned repositories.

## MCP integration (separate, disabled by default)

The standalone MCP server is in `mcp_server/` and is not imported or started by the FastAPI application. It exposes eight read-only tools and uses the existing repository index, Tree-sitter symbols, graph, Adaptive RAG, and deterministic claim verifier. It is disabled unless `CODEFORGE_MCP_ENABLED=true`, restricts repositories to the explicit allowlist, excludes/redacts secrets, and defaults to local stdio. Streamable HTTP requires a 32+ character bearer token and loopback binding unless remote access is explicitly authorized; remote binding also requires explicit allowed hosts/origins. The server never edits files, executes code, runs shell commands, exposes Ollama/local databases directly, or falls back to paid OpenAI APIs.

```powershell
$env:CODEFORGE_MCP_ENABLED = "true"
$env:CODEFORGE_MCP_TRANSPORT = "stdio"
$env:CODEFORGE_MCP_REPOSITORIES = "<repository-id-or-name>"
.\.venv\Scripts\python.exe -m mcp_server
```

For a local authorized Streamable HTTP client:

```powershell
$env:CODEFORGE_MCP_ENABLED = "true"
$env:CODEFORGE_MCP_TRANSPORT = "streamable-http"
$env:CODEFORGE_MCP_HOST = "127.0.0.1"
$env:CODEFORGE_MCP_PORT = "8765"
$env:CODEFORGE_MCP_API_TOKEN = "<random-at-least-32-characters>"
$env:CODEFORGE_MCP_REPOSITORIES = "<repository-id-or-name>"
.\.venv\Scripts\python.exe -m mcp_server
```

The MCP endpoint is `/mcp`; authorized clients send `Authorization: Bearer <token>`. See [docs/MCP.md](docs/MCP.md) for tool schemas, authorization/security rules, local-client tests, and ChatGPT compatibility preparation. Current HTTP auth is a static bearer token for trusted clients; production ChatGPT OAuth 2.1/resource-server setup and genuine ChatGPT connector testing are not claimed or implemented. Run the MCP regression suite with `.\.venv\Scripts\python.exe -m pytest tests/test_mcp_server.py -q`.

## Render deployment

Follow [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for the Render Blueprint, exact setup steps, storage, costs, and free-tier limitations. It uses free static React hosting and a free Python API with ephemeral storage; SQLite and repository clones may be lost after restarts or spin-down. The public demo is a synthetic, static, read-only sample; the API remains owner-authenticated. The Blueprint is not deployed or live-verified. No paid AI providers are configured by default.

## Optional local containers

The included `Dockerfile.backend`, `Dockerfile.frontend`, and `compose.yaml` provide a loopback-only local/container deployment foundation:

```powershell
Copy-Item .env.example .env
docker compose up --build -d backend frontend
```

Open `http://127.0.0.1:5173`. SQLite and bare repositories are retained in the `codeforge-workspace` named volume. Set a random `CODEFORGE_API_TOKEN` of at least 32 characters in `.env` to enable API authentication, then enter it once in Settings to create an HttpOnly browser session.

Qdrant is isolated behind an opt-in Compose profile:

```powershell
docker compose --profile qdrant up --build -d
```

Set `QDRANT_URL=http://host.docker.internal:6333` when the backend container connects to a host-bound Qdrant service. Container and Qdrant ports are bound to loopback only. This is deployment preparation, not a claim that production authentication, shared persistence, TLS, or container isolation has been operationally verified.

## Optional Qdrant on Windows

Docker Desktop is not installed in the verified environment; its installer required administrator elevation. Do not bypass Windows security or attempt an elevated install without authorization.

1. Ask an administrator to install Docker Desktop from [docker.com/products/docker-desktop](https://www.docker.com/products/docker-desktop/), select the WSL 2 backend, and complete any required restart.
2. Start Docker Desktop and verify it is ready with `docker version`.
3. Create persistent storage and bind Qdrant to loopback only:

   ```powershell
   docker volume create codeforge-qdrant
   docker run --name codeforge-qdrant --restart unless-stopped `
     -p 127.0.0.1:6333:6333 `
     -v codeforge-qdrant:/qdrant/storage `
     qdrant/qdrant:v1.13.4
   ```

4. Verify the service and collection configuration:

   ```powershell
   Invoke-RestMethod http://127.0.0.1:6333/collections
   ```

5. Keep `QDRANT_URL=http://127.0.0.1:6333`; then index embeddings in the UI and inspect `http://127.0.0.1:6333/collections/codeforge`. The collection should match the configured embedding dimension (768 for the verified Nomic model) and cosine distance. Confirm actual point insertion and filtered retrieval before describing Qdrant as operational.

## API overview

FastAPI docs are at `http://127.0.0.1:8000/docs`.

| Method | Endpoint | Purpose |
| --- | --- | --- |
| `GET` | `/repositories` | List imported repositories |
| `POST` | `/repositories/import` | Import a public GitHub repository |
| `GET` | `/repositories/{id}/refresh-status` | Compare indexed and remote commits |
| `POST` | `/repositories/{id}/refresh` | Explicitly refresh the read-only snapshot |
| `GET` | `/repositories/{id}/files` | List indexed files |
| `GET` | `/repositories/{id}/content?path=...` | Read an eligible Git blob |
| `POST` | `/repositories/{id}/search/index` | Build/update the keyword index |
| `GET` | `/repositories/{id}/search?q=...` | Keyword retrieval |
| `POST` | `/repositories/{id}/semantic-search` | Hybrid evidence retrieval without LLM synthesis |
| `POST` | `/repositories/{id}/embeddings/index` | Generate missing real embedding chunks |
| `POST` | `/repositories/{id}/rag/query` | LangGraph retrieval and optional LLM answer |
| `POST` | `/repositories/{id}/workflow/draft` | Generate a review-only debug/refactor/test draft |
| `POST` | `/repositories/{id}/workflow/runs` | Persist a draft for explicit approval review |
| `GET` | `/repositories/{id}/workflow/runs` | Read workflow approval history |
| `GET` | `/repositories/{id}/graph` | Repository intelligence graph (nodes/edges) |
| `GET` | `/providers/status` | Check configured provider availability/resources |
| `GET` | `/evaluation/summary` | Local indexing/workflow coverage counts |
| `GET` | `/api/evaluation/experiments` | Direct-API alias for `/evaluation/experiments` (and other `/api/evaluation/*` routes) |
| `GET` | `/evaluation/phase63/summary` | Phase 6.3 verification/dataset/performance/statistical/review summary |
| `GET` | `/evaluation/phase63/review/queue` | Human answer-correctness review queue (900 saved rows) |
| `POST` | `/evaluation/phase63/review/decisions` | Save explicit human review decisions with reviewer and rubric |
| `GET` | `/evaluation/phase63/review/export.csv` | Export the review queue including pending rows |

## Verification

Run from the root:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
Set-Location frontend
npm run lint
npm run build
npm run test
```

Most backend tests do not require live AI services and mock provider boundaries; the MCP `explain_code` test uses local Ollama and skips if it is unavailable. The MCP suite also uses a real stdio client and an authorized Streamable HTTP client with bearer-token rejection. The frontend build type-checks and bundles the app, oxlint is clean, and Vitest covers the dashboard and validation views.

Final Phase 9 check: full backend 241 passed, frontend 27/27 Vitest with clean lint and a successful 2914-module production build, 64 browser captures with no console errors or horizontal overflow, and 25/25 interaction checks (theme, graph controls/search, MCP status, review save/CSV/cleanup back to 900 pending, search, grounded Assistant answer, Activity/Settings, mobile menu/Escape, skip link). The live dashboard is 900/900 with 0 error rows; the review DB is empty after the smoke cleanup; no push/merge/deploy was performed. See `docs/screenshots/VERIFICATION.md`, `docs/phase9-acceptance/README.md`, and `docs/RELEASE_NOTES.md` for scope, verification, and known limitations.

### Retrieval evaluation

Run a measured, repository-scoped hybrid retrieval case against a repository already imported and indexed on this machine:

```powershell
.\.venv\Scripts\python.exe .\evaluation\run_retrieval.py `
  --repository-id <local-repository-id> `
  --query "validate_repository_url" `
  --expected-path app/services/repository_service.py
```

The tool reports retrieval mode, latency, retrieved paths, recall@k, and reciprocal rank. Results depend on the imported snapshot, configured embedding provider, and available local indexes. See [evaluation/README.md](evaluation/README.md) for the actual smoke-test record and its limits.

## Security and limitations

- Imported content is untrusted. No host execution, test execution, patch application, or checkout is provided.
- Refresh is user-triggered, uses an HTTPS bare clone, stages a replacement snapshot, and applies metadata deltas transactionally. Renames are handled as delete plus add.
- Provider URLs with embedded credentials are rejected. Plain HTTP is permitted only for loopback endpoints; remote provider endpoints require HTTPS.
- The Render free-tier Blueprint uses ephemeral storage and protects API data with a single owner token. The public static demo contains only synthetic data and does not call the API. It is not multi-user authorization; do not share the token.
- Model output can still be incorrect despite grounding and citation validation; inspect every draft and source before relying on it.
- The separate MCP server is disabled by default and uses stdio/local mode unless explicitly started. Repository access is allowlist-backed, secret paths are excluded/redacted, and all tools are read-only. Streamable HTTP requires a bearer token and loopback binding unless remote access is explicitly authorized with allowed hosts/origins. It does not expose Ollama or local databases directly and does not execute code or write files. Production ChatGPT OAuth 2.1/resource-server integration and genuine ChatGPT connector connectivity are not claimed or implemented.
- Render hosting, secured sandboxing, broad model-quality evaluation, and remote provider operation remain unverified.

See [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/PROJECT_PROGRESS.md](docs/PROJECT_PROGRESS.md), [docs/ROADMAP.md](docs/ROADMAP.md), and [docs/PORTFOLIO.md](docs/PORTFOLIO.md).
