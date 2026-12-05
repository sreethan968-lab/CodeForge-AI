# CLAUDE.md

Guidance for coding sessions in this repository.

## Current scope

Days 1–4 are complete:

- FastAPI backend and React + TypeScript dashboard
- Public GitHub repository import as shallow bare clones
- SQLite persistence for repository and tracked-file metadata
- Read-only file browsing and source previews (maximum 1 MiB)
- Tree-sitter parsing and symbol indexing for Python, JavaScript, and TypeScript

Do not add semantic search, agent runtimes, vector databases, LLM clients, or sandbox execution unless a task explicitly asks for that phase. See `docs/ROADMAP.md`.

## Engineering rules

- Keep the backend split across `app/api`, `app/core`, `app/agents`, `app/services`, and `app/rag`.
- Use type hints on new Python functions.
- Prefer the standard library and dependencies already listed in `requirements.txt`.
- Do not hardcode secrets or add real API keys. `.env.example` documents non-secret settings only.
- Treat imported repository content as untrusted. Never execute it automatically.
- Do not install software globally, change Git config, or commit and push unless the user asks.
- Use Conventional Commits when a commit is requested (`feat:`, `fix:`, `docs:`, `test:`, `chore:`).
- Report real test and build output. Do not invent passing results.

## Local run

Backend, from the repository root:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend, in a second terminal:

```powershell
cd frontend
npm run dev
```

## Planned, not present

Semantic search, Qdrant, embeddings, LangGraph, PostgreSQL, LLM APIs, Docker sandbox, human approval, and an evaluation harness are future work. Describe them as such. See `docs/ARCHITECTURE.md`.
