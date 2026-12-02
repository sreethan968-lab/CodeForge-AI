# CODEFORGE AI

Agentic software-engineering platform foundation. Day 1 provides a FastAPI backend, a React dashboard, and local development wiring. Repository understanding, debugging, refactoring, test generation, and model calls are not implemented.

## Layout

- `app/` — FastAPI application (`api`, `core`, `agents`, `services`, `rag`)
- `tests/` — backend endpoint tests
- `frontend/` — Vite, React, and TypeScript dashboard
- `docs/` — architecture and roadmap
- `evaluation/` — placeholder for a future evaluation harness

## Requirements

- Windows PowerShell
- Python 3.13
- Node.js 26 and npm 11
- Git

Docker is not required for this foundation.

## Backend

From the repository root:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

If activation is blocked by execution policy, run the server without activating the environment:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- `GET http://127.0.0.1:8000/` returns the service name, version, and status.
- `GET http://127.0.0.1:8000/health` returns `{"status":"ok"}`.

Copy `.env.example` to `.env` only if you need to override host, port, or CORS origins. Do not put API keys in `.env`. None are used.

## Frontend

In a second PowerShell window:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://127.0.0.1:5173`. The dev server proxies `/api` to `http://127.0.0.1:8000` and removes the `/api` prefix, so the dashboard calls `/api/health` and `/api/`.

Start the backend before judging the connection status. If the API is down, the dashboard reports **Backend unreachable**.

Production build:

```powershell
cd frontend
npm run build
```

`npm run preview` uses the same `/api` proxy. Preview still needs the backend running on port 8000.

## Tests

From the repository root, with the virtual environment active:

```powershell
pytest
```

Or without activation:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## Scope

Planned later, and not installed or implemented now: LangGraph, Tree-sitter, Qdrant, PostgreSQL, LLM APIs, a Docker sandbox, human approval, and AI evaluation. See `docs/ROADMAP.md`.
