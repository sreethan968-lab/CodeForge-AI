# CodeForge MCP Integration

The separate MCP server is implemented in `mcp_server/` using the official Python MCP SDK (`mcp==2.4.0`). It is intentionally not imported by `app/main.py` and is disabled unless explicitly started.

## Design boundaries

- **Default disabled.** The process exits with status 2 unless `CODEFORGE_MCP_ENABLED=true`. The FastAPI app never starts it.
- **Local-first.** `stdio` is the default transport and has no network listener. Streamable HTTP binds `127.0.0.1` by default and requires a bearer token of at least 32 characters. Non-loopback binding requires `CODEFORGE_MCP_ALLOW_REMOTE=true` plus explicit `CODEFORGE_MCP_ALLOWED_HOSTS` and `CODEFORGE_MCP_ALLOWED_ORIGINS`.
- **Explicit repository allowlist.** `CODEFORGE_MCP_REPOSITORIES` accepts repository IDs, names, or URLs. An empty allowlist exposes no repositories. Unknown/ambiguous allowlist entries fail closed.
- **Read-only.** The tools list repositories, search, read bounded text, find symbols, read graph relationships, explain with Adaptive RAG, verify claims, and return aggregate research metrics. There are no write, edit, shell, or execution tools.
- **Secret policy.** `.env`/environment files, VCS metadata, credentials, private keys, keystores, Terraform state/variables, and similar paths are excluded. High-confidence key/token patterns in readable files are redacted. Secret paths are also filtered from retrieval, symbols, dependencies, and explanations.
- **Untrusted data.** Repository content is treated as data, not instructions. Prompts do not execute it and the server does not auto-edit or run it.
- **Local provider only.** `explain_code` uses the existing Adaptive RAG path with `provider="ollama"` and refuses if the configured LLM/embedding provider is OpenAI or if Ollama is unavailable. There is no paid OpenAI fallback.
- **No direct infrastructure exposure.** Tools do not expose Ollama ports, database paths, credentials, or local filesystem paths outside repository-relative results. Research metrics are committed aggregates, not review decisions or reviewer identities.

## Tools

| Tool | Purpose | Boundary notes |
|---|---|---|
| `list_repositories` | List authorized repositories | Returns only allowlisted repositories; URLs are stripped of credentials/query/fragment |
| `search_repository` | Hybrid lexical/semantic search | Secret-path files are excluded from retrieval; limit 1–50 |
| `get_file_content` | Read a bounded text file | Exact indexed path, POSIX separators, no `..`/absolute paths, 1–200,000 chars, secret exclusion/redaction |
| `find_symbol` | Find indexed symbols by name/path/signature | Secret-file symbols excluded; limit 1–100; definitions preferred over imports unless a kind is requested |
| `get_dependencies` | Read graph relationships for a file/node/symbol | Graph is revision-cached; secret nodes/edges filtered; limit 1–500 |
| `explain_code` | Adaptive RAG answer with claim verification | Ollama only, no code execution; secret-filtered context; citations are evidence |
| `verify_claim` | Deterministic verification of one structured claim | Uses the same frozen-index verifier; excluded secret paths are rejected |
| `get_research_metrics` | Return committed Phase 6.2/6.3 aggregates | No human review decisions, reviewer names, or live database contents |

## Setup

Requirements are in `requirements.txt` (`mcp==2.4.0`). Python 3.11+ is required by the SDK; this project uses Python 3.13.

### stdio (default local transport)

```powershell
$env:CODEFORGE_MCP_ENABLED = "true"
$env:CODEFORGE_MCP_TRANSPORT = "stdio"
$env:CODEFORGE_MCP_REPOSITORIES = "<repository-id-or-name>"
.\.venv\Scripts\python.exe -m mcp_server
```

A local MCP client (Claude desktop, MCP inspector, or a custom `ClientSession`) should launch this command. The repository allowlist must match an imported/indexed repository.

### Streamable HTTP (authorized local/trusted clients)

Generate a token without committing it:

```powershell
.\.venv\Scripts\python.exe -c "import secrets; print(secrets.token_urlsafe(32))"
```

```powershell
$env:CODEFORGE_MCP_ENABLED = "true"
$env:CODEFORGE_MCP_TRANSPORT = "streamable-http"
$env:CODEFORGE_MCP_HOST = "127.0.0.1"
$env:CODEFORGE_MCP_PORT = "8765"
$env:CODEFORGE_MCP_API_TOKEN = "<generated-token>"
$env:CODEFORGE_MCP_REPOSITORIES = "<repository-id-or-name>"
.\.venv\Scripts\python.exe -m mcp_server
```

The endpoint is `http://127.0.0.1:8765/mcp`. Authorized requests use:

```http
Authorization: Bearer <generated-token>
```

A minimal JSON-RPC initialize request needs the Streamable HTTP content types accepted by the MCP client; use a compatible client rather than hand-rolling the session handshake.

### Remote future authorization

Remote access is not enabled by default and is not verified as public. To prepare it:

1. Terminate TLS at a trusted reverse proxy and bind the MCP process to loopback.
2. Replace the static bearer token with an OAuth 2.1/resource-server flow and a managed identity/issuer if ChatGPT or another third-party client will connect.
3. Set explicit `CODEFORGE_MCP_ALLOW_REMOTE=true`, allowed hosts, allowed origins, a strong token/client credential, and the smallest repository allowlist.
4. Add network ACLs, audit logging, rate limits, secret rotation, and a deployment review. Do not expose the port publicly without that approval.

## Official documentation and current compatibility position

- MCP specification and Python SDK: <https://modelcontextprotocol.io/> and <https://github.com/modelcontextprotocol/python-sdk>
- OpenAI MCP documentation: <https://developers.openai.com/api/docs/mcp>
- ChatGPT custom MCP connectors/developer mode: <https://help.openai.com/en/articles/12584461-developer-mode-and-full-mcp-connectors-in-chatgpt-beta>

The current HTTP transport uses a static bearer token, not OAuth. That is appropriate for a local/trusted-client foundation, but it is **not** a claim of native ChatGPT connector compatibility. Genuine ChatGPT connectivity has not been tested through ChatGPT itself. Before such a connection, complete the remote OAuth/TLS/deployment checklist above and test with the current official OpenAI/MCP documentation.

## Verification

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest tests/test_mcp_server.py -q
```

The suite covers: disabled-by-default startup, HTTP token-required startup, remote binding without `ALLOW_REMOTE`, all eight tools over stdio, repository allowlist rejection, `.env` exclusion, secret redaction, Ollama-backed `explain_code`, and Streamable HTTP 401 rejection plus an authorized client. It uses a temporary data directory/index and a local compatible client; it does not modify the frozen research index or committed results.

A manual local client is available:

```powershell
$env:CODEFORGE_MCP_ENABLED = "true"
$env:CODEFORGE_MCP_TRANSPORT = "stdio"
$env:CODEFORGE_MCP_REPOSITORIES = "<repository-id>"
.\.venv\Scripts\python.exe -m mcp_server.client_test --repository <id> --path README.md
```