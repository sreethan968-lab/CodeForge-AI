# CODEFORGE AI

CODEFORGE AI is a local, repository-aware software engineering platform. It imports public GitHub repositories, persists repository and file metadata in SQLite, provides a read-only source browser, and can extract basic code structure from Python, JavaScript, and TypeScript files. AI assistance and semantic code intelligence remain future work.

## Current capabilities

- Validate public HTTPS GitHub repository URLs and import repositories as shallow, bare Git clones. Imported code is never checked out or executed.
- Persist repository metadata and tracked-file metadata in a local SQLite database. Repeated imports of the same repository URL reuse the existing record.
- Detect common programming languages and file formats from their extensions.
- Browse and filter indexed files by path and detected language.
- Retrieve tracked source from Git objects for read-only preview. Known binary files, binary content, invalid UTF-8, and files over 1 MiB are not previewed.
- Count only eligible indexed files in repository metadata. Valid Unicode paths are supported; Git paths that are not valid UTF-8 or that fail the safe relative-path checks are excluded from both the index and metadata.
- Display source with syntax highlighting, line numbers, and a copy action. The Code Explorer is lazy-loaded.
- On request, parse supported files with Tree-sitter and persist functions, classes, methods, imports, signatures, source lines, and parse status. Select a symbol to navigate to its source line.
- Index one selected file or request structure indexing for all eligible indexed repository files.
- Build a persistent local code-search index and rank repository files by source, path, language, and symbol text using BM25-style lexical matching.
- Search from the dashboard and inspect ranked snippets with source-line locations and indexed Git object revisions.
- Ask the evidence-grounded Assistant for repository matches without sending prompts to an external model or modifying code.
- Keep test-running and activity workflows as clearly labeled future capabilities.

Only files tracked at the imported repository's `HEAD` are indexed. The import operation requires Git and network access to public GitHub repositories.

## Architecture

```text
React + TypeScript dashboard
  -> Vite /api proxy
       -> FastAPI
            -> repository import and read-only Git services
            -> SQLite: workspace/codeforge.db
            -> bare clones: workspace/repositories/<repository-id>
```

The backend is organized under `app/api`, `app/core`, `app/models`, and `app/services`; `app/agents` and `app/rag` are reserved. Tree-sitter adapters live under `app/services/code_parsing`, with analysis status and symbols stored in additive SQLite tables. The frontend is a Vite application under `frontend/`. More detail is in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), and planned work is in [docs/ROADMAP.md](docs/ROADMAP.md).

## Technology stack

- **Backend:** Python 3.13, FastAPI, Pydantic, SQLite, Git subprocesses, Tree-sitter (Python, JavaScript, TypeScript grammars)
- **Frontend:** React, TypeScript, Vite, Lucide React, Geist fonts, PrismLight syntax highlighting
- **Tests:** Pytest and FastAPI's test client

Qdrant, embeddings, LangGraph, LLM APIs, PostgreSQL, and isolated execution are not installed or implemented.

## Requirements

- Windows PowerShell
- Python 3.13
- Node.js and npm compatible with the versions in `frontend/package-lock.json`
- Git on `PATH`

## Installation

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Install frontend dependencies in a second PowerShell window:

```powershell
cd frontend
npm ci
```

## Run the application

Start the backend from the repository root:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Start the frontend in a second window:

```powershell
cd frontend
npm run dev
```

Open `http://127.0.0.1:5173`. Vite proxies `/api` requests to `http://127.0.0.1:8000`. The development API's CORS allowlist is restricted to the two local Vite origins. SQLite data and cloned repositories are stored under the ignored `workspace/` directory.

## API

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/` | Service name, version, and status |
| `GET` | `/health` | Health status |
| `GET` | `/repositories` | List persisted repositories |
| `POST` | `/repositories/import` | Validate and import a public GitHub URL; returns `201` for a new import and `200` for an existing import |
| `GET` | `/repositories/{repository_id}` | Get persisted repository metadata |
| `GET` | `/repositories/{repository_id}/files` | List indexed files and preview eligibility |
| `GET` | `/repositories/{repository_id}/content?path=...` | Retrieve eligible source content from a Git blob |
| `GET` | `/repositories/{repository_id}/structure?path=...` | Get parse status and stored symbols for an indexed file |
| `POST` | `/repositories/{repository_id}/structure/index?path=...` | Parse and persist one file; omit `path` to index the repository's eligible files |
| `POST` | `/repositories/{repository_id}/search/index` | Build the local source and symbol search index |
| `GET` | `/repositories/{repository_id}/search?q=...&limit=20` | Rank matching files with source snippets and line locations |
| `POST` | `/repositories/{repository_id}/assistant/query` | Return repository-grounded evidence for a local question |
| `POST` | `/repositories/{repository_id}/workflow/plan` | Create a read-only debug, refactor, or test workflow plan |
| `POST` | `/repositories/{repository_id}/workflow/draft` | Generate a review-only LangGraph AI draft from repository evidence |
| `POST` | `/repositories/{repository_id}/workflow/runs` | Create an approval-gated workflow run |
| `GET` | `/repositories/{repository_id}/workflow/runs` | List persisted workflow-run activity |
| `POST` | `/repositories/{repository_id}/workflow/runs/{run_id}/decision` | Approve or reject a pending workflow run |
| `GET` | `/evaluation/summary` | Report local repository, index, symbol, search, and workflow coverage |
| `GET` | `/providers/status` | Report configured and live Ollama/OpenAI-compatible/Qdrant availability |
| `POST` | `/repositories/{repository_id}/embeddings/index` | Generate real provider embeddings for indexed source chunks |
| `POST` | `/repositories/{repository_id}/rag/query` | Retrieve grounded evidence and optionally synthesize with a configured LLM |

Interactive API documentation is available at `http://127.0.0.1:8000/docs` while the backend is running.

## Verification

Run backend tests from the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Build the production frontend from its directory:

```powershell
cd frontend
npm run build
```

The build is split into a 244.24 kB main JavaScript asset (76.23 kB gzip) and a 133.71 kB lazy-loaded Code Explorer asset (44.78 kB gzip). The explorer asset remains about 79.32% smaller than its original 646.57 kB size.

## Known limitations

- Import supports public GitHub repositories over HTTPS only; private repositories and other Git hosts are unsupported.
- Import indexes the fetched `HEAD` snapshot, not every branch or commit. It performs no checkout and executes no imported code.
- File language detection is extension-based. Tree-sitter support is limited to Python, JavaScript, and TypeScript; extraction is structural and is not semantic search or full language analysis.
- Structure indexing is explicitly requested and may report parser errors for malformed source. It does not execute imported code.
- Git filenames must decode as strict UTF-8 and pass safe relative-path validation. Unsupported names are excluded rather than lossy-decoded, so metadata counts match the files the explorer can address.
- Previews are limited to UTF-8 text up to 1 MiB. Binary detection uses known extensions plus content checks.
- Metadata uses a local SQLite database. There is no multi-user service, authentication, or remote database.
- Assistant, analysis, test execution, activity logging, and code modification are not implemented.

## Development roadmap

Days 1–3 deliver the foundation, public repository import, persistence, indexing, and Code Explorer. Day 4 adds Tree-sitter structure parsing and persistent symbols for Python, JavaScript, and TypeScript. Later work may add semantic retrieval, repository-aware AI workflows, human approval, and isolated execution; none of those later capabilities are implemented.
