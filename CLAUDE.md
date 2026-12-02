# CLAUDE.md

Guidance for coding sessions in this repository.

## Current scope

Day 1 is a foundation only:

- FastAPI app with `GET /` and `GET /health`
- React + TypeScript dashboard with placeholders
- Local Vite proxy and restricted development CORS
- Pytest coverage for the two endpoints

Do not add agent runtimes, parsers, vector databases, LLM clients, or sandbox execution unless a task explicitly asks for that phase.

## Engineering rules

- Keep the backend split across `app/api`, `app/core`, `app/agents`, `app/services`, and `app/rag`.
- Use type hints on new Python functions.
- Prefer the standard library and the dependencies already listed in `requirements.txt`.
- Do not hardcode secrets or add real API keys. `.env.example` documents non-secret settings only.
- Do not execute code from repositories a user imports. Import and execution are not implemented.
- Do not install software globally, change Git config, or commit and push unless the user asks.
- Use Conventional Commits when a commit is requested (`feat:`, `fix:`, `docs:`, `test:`, `chore:`).
- Report real test and build output. Do not invent passing results.

## Local run

Backend:

```powershell
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend, second terminal:

```powershell
cd frontend
npm run dev
```

## Planned, not present

LangGraph, Tree-sitter, Qdrant, PostgreSQL, LLM APIs, Docker sandbox, human approval, and an evaluation harness. Describe them as future work. See `docs/ARCHITECTURE.md`.
